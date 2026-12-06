from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from app.ai.openai_compatible import OpenAICompatibleLLM
from app.core.config import Settings
from app.core.errors import AppError


def make_settings(**overrides) -> Settings:
    values = {
        "app_env": "test",
        "debug": True,
        "cookie_secure": False,
        "session_secret": "x" * 48,
        "llm_mode": "real",
        "llm_api_key": "test-key-not-real",
        "llm_model": "test-model",
        "llm_provider_label": "Test Provider",
        "llm_base_url": "https://example.test/v1",
        "llm_timeout_seconds": 5,
        "llm_json_mode": True,
        "llm_max_retries": 0,
    }
    values.update(overrides)
    return Settings(**values)


def run_extract(handler, narrative: str = "周五晚上发生了一件事。", settings=None):
    async def runner():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            client = OpenAICompatibleLLM(
                settings or make_settings(), http_client=http_client
            )
            return await client.extract(narrative)

    return asyncio.run(runner())


def run_hypotheses(
    handler,
    narrative: str = "周五晚上发生了一件事。",
    analysis_context: str | None = None,
    settings=None,
):
    async def runner():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            client = OpenAICompatibleLLM(
                settings or make_settings(), http_client=http_client
            )
            return await client.generate_hypotheses(
                narrative, analysis_context
            )

    return asyncio.run(runner())


def test_openai_compatible_success_and_excerpt_validation() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload["model"] == "test-model"
        assert payload["response_format"] == {"type": "json_object"}
        assert request.headers["authorization"] == "Bearer test-key-not-real"
        content = json.dumps(
            {
                "items": [
                    {
                        "category": "fact",
                        "text": "周五晚上发生了一件事。",
                        "source_excerpt": "周五晚上",
                    },
                    {
                        "category": "inference",
                        "text": "我猜测对方可能很忙。",
                        "source_excerpt": "原文里没有这句话",
                    },
                ]
            },
            ensure_ascii=False,
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": content}}]},
        )

    result = run_extract(handler)
    assert result.mode == "real"
    assert result.is_ai_generated is True
    assert result.model == "test-model"
    assert result.provider == "Test Provider"
    assert "test-model" in result.label
    assert result.items[0].source_excerpt == "周五晚上"
    assert result.items[1].source_excerpt is None
    assert result.prompt_version == "stage3-v1"


def test_public_preview_counts_outbound_attempts_across_clients(tmp_path) -> None:
    settings = make_settings(
        preview_call_ledger=tmp_path / "calls.sqlite3",
        preview_llm_call_limit=1,
    )
    attempts = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        return httpx.Response(503)

    with pytest.raises(AppError):
        run_extract(handler, settings=settings)
    with pytest.raises(AppError) as blocked:
        run_extract(handler, settings=settings)
    assert blocked.value.code == "PREVIEW_QUOTA_EXHAUSTED"
    assert len(attempts) == 1


def test_reasoning_effort_is_passed_when_provider_requires_it() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["reasoning_effort"] == "no_think"
        return httpx.Response(200, json={
            "choices": [{"message": {"content": '{"items":[]}'}}],
        })

    run_extract(handler, settings=make_settings(llm_reasoning_effort="no_think"))


def test_generation_request_contains_edited_analysis_context() -> None:
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        captured["user_content"] = payload["messages"][1]["content"]
        content = json.dumps(
            {
                "items": [
                    {
                        "name": "一个假设",
                        "description": "描述",
                        "why_compatible": "不矛盾",
                        "missing_info": "缺少信息",
                        "gentle_question": "可以问问吗？",
                    }
                ]
            },
            ensure_ascii=False,
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": content}}]},
        )

    edited = "用户编辑后的唯一事实 SENTINEL_EDITED_24680"
    deleted = "已经被删除的旧事实 SENTINEL_DELETED_13579"
    context = (
        "【用户所述的事实】\n"
        f"- {edited}\n"
        "【用户的推测】\n"
        "- 用户保留的推测"
    )
    result = run_hypotheses(handler, analysis_context=context)
    assert len(result.items) == 1
    assert edited in captured["user_content"]
    assert deleted not in captured["user_content"]
    assert "用户所述的事实" in captured["user_content"]


def test_openai_compatible_timeout_is_friendly() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout", request=request)

    with pytest.raises(AppError) as raised:
        run_extract(handler)
    assert raised.value.code == "LLM_TIMEOUT"
    assert raised.value.status_code == 504


def test_openai_compatible_invalid_json_is_friendly() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "这不是 JSON"}}]},
        )

    with pytest.raises(AppError) as raised:
        run_extract(handler)
    assert raised.value.code == "LLM_INVALID_JSON"


def test_openai_compatible_schema_error_is_friendly() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        content = json.dumps(
            {"items": [{"category": "diagnosis", "text": "标签"}]}
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": content}}]},
        )

    with pytest.raises(AppError) as raised:
        run_extract(handler)
    assert raised.value.code == "LLM_SCHEMA_ERROR"


def test_openai_compatible_auth_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "invalid key"}})

    with pytest.raises(AppError) as raised:
        run_extract(handler)
    assert raised.value.code == "LLM_AUTH_ERROR"


def test_openai_compatible_rate_limit() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "rate limited"}})

    with pytest.raises(AppError) as raised:
        run_extract(handler)
    assert raised.value.code == "LLM_RATE_LIMITED"


def test_real_mode_without_key_is_not_configured() -> None:
    async def runner():
        client = OpenAICompatibleLLM(make_settings(llm_api_key=""))
        return await client.extract("测试叙述")

    with pytest.raises(AppError) as raised:
        asyncio.run(runner())
    assert raised.value.code == "LLM_NOT_CONFIGURED"
    assert raised.value.status_code == 503



def run_share_draft(
    handler,
    narrative: str = "周五晚上发生了一件事。",
    analysis_context: str | None = None,
    settings=None,
):
    async def runner():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            client = OpenAICompatibleLLM(
                settings or make_settings(), http_client=http_client
            )
            return await client.draft_share(narrative, analysis_context)

    return asyncio.run(runner())


def test_share_draft_sends_only_current_user_content() -> None:
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        captured["user_content"] = payload["messages"][1]["content"]
        content = json.dumps(
            {
                "memory": "我记得：对方临时取消了见面。",
                "known_info": "当时我知道我们约好了周末见面。",
                "feelings": "我有点失落。",
                "hope": "我希望下次能提前说一声。",
            },
            ensure_ascii=False,
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": content}}]},
        )

    partner_sentinel = "PARTNER_PRIVATE_SENTINEL_97531"
    result = run_share_draft(
        handler,
        narrative="虚构：对方临时取消了见面，我有点失落。",
        analysis_context="【用户所述的事实】\n- 对方临时取消了见面",
    )
    assert result.memory
    assert result.mode == "real"
    assert result.is_ai_generated is True
    assert "对方临时取消了见面" in captured["user_content"]
    assert "用户所述的事实" in captured["user_content"]
    assert partner_sentinel not in captured["user_content"]
