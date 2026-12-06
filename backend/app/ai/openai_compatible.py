from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import ValidationError

from app.ai.base import LLMClient
from app.ai.prompts import (
    EXPRESSION_PROMPT_VERSION,
    HYPOTHESIS_PROMPT_VERSION,
    PROMPT_VERSION,
    SHARE_DRAFT_PROMPT_VERSION,
    EXPRESSION_SYSTEM_PROMPT,
    HYPOTHESIS_SYSTEM_PROMPT,
    SHARE_DRAFT_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
)
from app.ai.schemas import (
    ExpressionFeedback,
    ExpressionResult,
    ExtractionItem,
    ExtractionResponse,
    ExtractionResult,
    HypothesisGenerationResponse,
    HypothesisResult,
    ShareDraftFields,
    ShareDraftResult,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.core.preview_limits import reserve_preview_call

logger = logging.getLogger(__name__)


def _extract_json_object(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("no JSON object found")
    return json.loads(text[start : end + 1])


def _normalize_source_excerpts(
    narrative: str, items: list[ExtractionItem]
) -> list[ExtractionItem]:
    normalized_narrative = " ".join(narrative.split())
    normalized: list[ExtractionItem] = []
    seen: set[tuple[str, str]] = set()

    for item in items:
        key = (item.category, item.text)
        if key in seen:
            continue
        seen.add(key)

        excerpt = item.source_excerpt
        if excerpt:
            normalized_excerpt = " ".join(excerpt.split())
            if normalized_excerpt not in normalized_narrative:
                excerpt = None
        normalized.append(
            item.model_copy(update={"source_excerpt": excerpt})
        )
    return normalized


class OpenAICompatibleLLM(LLMClient):
    """OpenAI 兼容 Chat Completions 适配器。

    只把当前任务需要的最小内容发送给配置的模型。具体发送范围在 UI 和
    API 中说明；密钥只在服务端读取。
    """

    def __init__(
        self,
        settings: Settings,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    async def extract(self, narrative: str) -> ExtractionResult:
        parsed, actual_model = await self._chat_json(
            SYSTEM_PROMPT,
            f"请整理以下事件经过：\n\n{narrative}",
            log_label="extraction",
        )
        try:
            response = ExtractionResponse.model_validate(parsed)
        except ValidationError as exc:
            raise AppError(
                "LLM_SCHEMA_ERROR",
                "模型返回的结构不符合要求，请重试。",
                status_code=502,
            ) from exc

        items = _normalize_source_excerpts(narrative, response.items)
        return ExtractionResult(
            items=items,
            provider=self.settings.llm_provider_label,
            model=actual_model,
            mode="real",
            is_ai_generated=True,
            label=f"{actual_model} 生成 · 请自行核对",
            prompt_version=PROMPT_VERSION,
        )

    async def generate_hypotheses(
        self, narrative: str, analysis_context: str | None = None
    ) -> HypothesisResult:
        context_block = (
            "\n\n用户当前保留的四类整理（其中“事实”是用户所述，"
            "不是独立核实的客观真相）：\n"
            + analysis_context
            if analysis_context
            else "\n\n（用户尚未保留四类整理；只根据原始叙述谨慎生成。）"
        )
        parsed, actual_model = await self._chat_json(
            HYPOTHESIS_SYSTEM_PROMPT,
            f"请根据以下事件经过生成可能世界：\n\n{narrative}{context_block}",
            log_label="hypotheses",
        )
        try:
            response = HypothesisGenerationResponse.model_validate(parsed)
        except ValidationError as exc:
            raise AppError(
                "LLM_SCHEMA_ERROR",
                "模型返回的可能世界结构不符合要求，请重试。",
                status_code=502,
            ) from exc

        items = []
        seen_names: set[str] = set()
        for item in response.items:
            if item.name in seen_names:
                continue
            seen_names.add(item.name)
            items.append(item)
            if len(items) >= 3:
                break

        return HypothesisResult(
            items=items,
            provider=self.settings.llm_provider_label,
            model=actual_model,
            mode="real",
            is_ai_generated=True,
            label=f"{actual_model} 生成 · 请自行核对",
            prompt_version=HYPOTHESIS_PROMPT_VERSION,
        )

    async def check_expression(
        self,
        narrative: str,
        draft: str,
        hypotheses: list[str],
        analysis_context: str | None = None,
    ) -> ExpressionResult:
        hypothesis_text = (
            "\n".join(f"- {name}" for name in hypotheses[:3])
            if hypotheses
            else "（尚未生成可能世界摘要）"
        )
        context_block = (
            "\n\n用户当前保留的四类整理（其中“事实”是用户所述，"
            "不是独立核实的客观真相）：\n"
            + analysis_context
            if analysis_context
            else "\n\n（用户尚未保留四类整理。）"
        )
        user_content = (
            f"事件经过：\n{narrative}\n\n"
            f"我准备说的话：\n{draft}\n\n"
            f"当前可能世界摘要：\n{hypothesis_text}"
            f"{context_block}"
        )
        parsed, actual_model = await self._chat_json(
            EXPRESSION_SYSTEM_PROMPT,
            user_content,
            log_label="expression",
        )
        try:
            feedback = ExpressionFeedback.model_validate(parsed)
        except ValidationError as exc:
            raise AppError(
                "LLM_SCHEMA_ERROR",
                "模型返回的表达反馈结构不符合要求，请重试。",
                status_code=502,
            ) from exc

        return ExpressionResult(
            feedback=feedback,
            provider=self.settings.llm_provider_label,
            model=actual_model,
            mode="real",
            is_ai_generated=True,
            label=f"{actual_model} 生成 · 请自行核对",
            prompt_version=EXPRESSION_PROMPT_VERSION,
        )

    async def draft_share(
        self, narrative: str, analysis_context: str | None = None
    ) -> ShareDraftResult:
        context_block = (
            "\n\n用户当前保留的四类整理（其中“事实”是用户所述，"
            "不是独立核实的客观真相）：\n"
            + analysis_context
            if analysis_context
            else "\n\n（用户尚未保留四类整理；只根据原始叙述谨慎整理。）"
        )
        parsed, actual_model = await self._chat_json(
            SHARE_DRAFT_SYSTEM_PROMPT,
            f"请根据以下我自己的内容，整理一份准备给对方看的分享草稿：\n\n"
            f"{narrative}{context_block}",
            log_label="share_draft",
        )
        try:
            fields = ShareDraftFields.model_validate(parsed)
        except ValidationError as exc:
            raise AppError(
                "LLM_SCHEMA_ERROR",
                "模型返回的分享草稿结构不符合要求，请重试。",
                status_code=502,
            ) from exc

        return ShareDraftResult(
            **fields.model_dump(),
            provider=self.settings.llm_provider_label,
            model=actual_model,
            mode="real",
            is_ai_generated=True,
            label=f"{actual_model} 草稿 · 可编辑，未分享",
            prompt_version=SHARE_DRAFT_PROMPT_VERSION,
        )

    async def _chat_json(
        self,
        system_prompt: str,
        user_content: str,
        log_label: str,
    ) -> tuple[dict[str, Any], str]:
        if not self.settings.llm_api_key.strip():
            raise AppError(
                "LLM_NOT_CONFIGURED",
                "尚未配置模型 API Key。请在本地 .env 中设置 LLM_API_KEY，或使用 LLM_MODE=mock。",
                status_code=503,
            )

        url = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
        parsed_url = urlparse(url)
        started = time.perf_counter()
        logger.info(
            "llm %s input chars=%d sha256_prefix=%s base_host=%s",
            log_label,
            len(user_content),
            hashlib.sha256(user_content.encode("utf-8")).hexdigest()[:12],
            parsed_url.hostname or "<invalid>",
        )

        payload: dict[str, Any] = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": self.settings.llm_temperature,
            "max_tokens": self.settings.llm_max_output_tokens,
        }
        if self.settings.llm_json_mode:
            payload["response_format"] = {"type": "json_object"}
        if self.settings.llm_reasoning_effort:
            payload["reasoning_effort"] = self.settings.llm_reasoning_effort

        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key.strip()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if self._http_client is not None:
            response = await self._request_with_retries(
                self._http_client, url, headers, payload
            )
        else:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self.settings.llm_timeout_seconds)
            ) as client:
                response = await self._request_with_retries(
                    client, url, headers, payload
                )

        self._raise_for_status(response)

        try:
            body = response.json()
        except ValueError as exc:
            raise AppError(
                "LLM_INVALID_RESPONSE",
                "模型服务返回了无法解析的响应，请稍后重试。",
                status_code=502,
            ) from exc

        actual_model = str(body.get("model") or self.settings.llm_model)
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise AppError(
                "LLM_INVALID_RESPONSE",
                "模型服务没有返回可用的消息内容，请稍后重试。",
                status_code=502,
            )
        choice = choices[0] if isinstance(choices[0], dict) else {}
        finish_reason = choice.get("finish_reason")
        usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
        request_id = response.headers.get("x-request-id")
        rate_headers = {
            key: value
            for key, value in response.headers.items()
            if "ratelimit" in key.lower() or "quota" in key.lower()
        }
        logger.info(
            "llm %s response actual_model=%s requested_model=%s finish=%s "
            "prompt_tokens=%s completion_tokens=%s request_id=%s rate_headers=%s",
            log_label,
            actual_model,
            self.settings.llm_model,
            finish_reason,
            usage.get("prompt_tokens"),
            usage.get("completion_tokens"),
            request_id,
            rate_headers,
        )
        if actual_model != self.settings.llm_model:
            logger.warning(
                "llm %s model mismatch requested=%s actual=%s",
                log_label,
                self.settings.llm_model,
                actual_model,
            )
        if finish_reason == "length":
            raise AppError(
                "LLM_INCOMPLETE_RESPONSE",
                "模型输出被截断，请缩短内容或重试。",
                status_code=502,
            )

        try:
            content = choice["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise AppError(
                "LLM_INVALID_RESPONSE",
                "模型服务没有返回可用的消息内容，请稍后重试。",
                status_code=502,
            ) from exc

        if isinstance(content, list):
            content = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict)
            )
        if not isinstance(content, str) or not content.strip():
            raise AppError(
                "LLM_EMPTY_RESPONSE",
                "模型没有返回内容，请补充叙述或重试。",
                status_code=502,
            )

        try:
            parsed = _extract_json_object(content)
        except (ValueError, json.JSONDecodeError) as exc:
            raise AppError(
                "LLM_INVALID_JSON",
                "模型返回的内容不是有效 JSON，请重试。",
                status_code=502,
            ) from exc

        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "llm %s completed model=%s duration_ms=%.1f",
            log_label,
            actual_model,
            elapsed_ms,
        )
        return parsed, actual_model

    async def _request_with_retries(
        self,
        client: httpx.AsyncClient,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
    ) -> httpx.Response:
        attempts = self.settings.llm_max_retries + 1
        for attempt in range(attempts):
            reserve_preview_call(
                self.settings.preview_call_ledger, "llm", self.settings.preview_llm_call_limit,
                database_url=self.settings.database_url,
            )
            try:
                response = await client.post(url, headers=headers, json=payload)
            except httpx.TimeoutException as exc:
                if attempt + 1 < attempts:
                    await asyncio.sleep(0.4 * (attempt + 1))
                    continue
                raise AppError(
                    "LLM_TIMEOUT",
                    "模型响应超时，请稍后重试或缩短叙述。",
                    status_code=504,
                ) from exc
            except httpx.RequestError as exc:
                if attempt + 1 < attempts:
                    await asyncio.sleep(0.4 * (attempt + 1))
                    continue
                raise AppError(
                    "LLM_NETWORK_ERROR",
                    "无法连接模型服务，请检查网络或服务地址。",
                    status_code=502,
                ) from exc

            if response.status_code in {429, 500, 502, 503, 504}:
                if attempt + 1 < attempts:
                    await asyncio.sleep(0.4 * (attempt + 1))
                    continue
            return response

        raise AppError(
            "LLM_UPSTREAM_ERROR",
            "模型服务暂时不可用，请稍后重试。",
            status_code=502,
        )

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.status_code in {401, 403}:
            raise AppError(
                "LLM_AUTH_ERROR",
                "模型服务鉴权失败，请检查服务端 API Key 配置。",
                status_code=502,
            )
        if response.status_code == 429:
            raise AppError(
                "LLM_RATE_LIMITED",
                "模型服务暂时达到频率限制，请稍后再试。",
                status_code=429,
            )
        if response.status_code >= 500:
            raise AppError(
                "LLM_UPSTREAM_ERROR",
                "模型服务暂时不可用，请稍后重试。",
                status_code=502,
            )
        if response.status_code >= 400:
            raise AppError(
                "LLM_REQUEST_REJECTED",
                f"模型服务拒绝了请求（HTTP {response.status_code}），请检查模型配置。",
                status_code=502,
            )
