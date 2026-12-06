from __future__ import annotations

import logging
import time
from urllib.parse import urlparse

import httpx

from app.core.config import Settings
from app.core.errors import AppError
from app.core.preview_limits import reserve_preview_call
from app.zhihu.base import ZhihuSearchClient
from app.zhihu.schemas import ZhihuSearchItem, ZhihuSearchResult

logger = logging.getLogger(__name__)


def _normalize_zhihu_url(value: str) -> str | None:
    """只保留知乎域名的 http(s) 链接，避免把外部跳转地址直接给用户。"""
    candidate = value.strip()
    if not candidate:
        return None
    parsed = urlparse(candidate)
    if parsed.scheme != "https":
        return None
    host = (parsed.hostname or "").lower()
    if host != "zhihu.com" and not host.endswith(".zhihu.com"):
        return None
    return candidate


class HttpZhihuSearchClient(ZhihuSearchClient):
    def __init__(
        self,
        settings: Settings,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._http_client = http_client

    async def _request_search(
        self,
        client: httpx.AsyncClient,
        url: str,
        params: dict[str, str | int],
        headers: dict[str, str],
    ) -> httpx.Response:
        limit = self.settings.preview_zhihu_call_limit
        if limit is not None:
            quota = await client.get(
                f"{self.settings.zhihu_api_base.rstrip('/')}/api/v1/quota",
                params={"APIIDs": "zhihu_search"},
                headers=headers,
            )
            try:
                body = quota.json() if quota.is_success else None
            except ValueError:
                body = None
            data = body.get("Data") if isinstance(body, dict) and body.get("Code") == 0 else []
            remaining = None
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and item.get("APIID") == "zhihu_search":
                        remaining = item.get("RemainingQuota")
                        break
            if type(remaining) is not int:
                raise AppError("ZHIHU_FREE_QUOTA_UNKNOWN", "暂时无法确认知乎免费额度。", status_code=503)
            if remaining <= 0:
                raise AppError("ZHIHU_FREE_QUOTA_EMPTY", "知乎免费搜索额度已用完。", status_code=429)
            reserve_preview_call(
                self.settings.preview_call_ledger, "zhihu", limit,
                database_url=self.settings.database_url,
            )
        return await client.get(url, params=params, headers=headers)

    async def search(self, query: str, count: int) -> ZhihuSearchResult:
        secret = self.settings.zhihu_access_secret.strip()
        if not secret:
            raise AppError(
                "ZHIHU_NOT_CONFIGURED",
                "尚未配置知乎 Access Secret。请在服务端 .env 中配置，或使用 Mock 搜索。",
                status_code=503,
            )

        url = f"{self.settings.zhihu_api_base.rstrip('/')}/api/v1/content/zhihu_search"
        params = {"Query": query, "Count": max(1, min(count, 10))}
        headers = {
            "Authorization": f"Bearer {secret}",
            "X-Request-Timestamp": str(int(time.time())),
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        started = time.perf_counter()
        try:
            if self._http_client is not None:
                response = await self._request_search(self._http_client, url, params, headers)
            else:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(self.settings.zhihu_timeout_seconds)
                ) as client:
                    response = await self._request_search(client, url, params, headers)
        except httpx.TimeoutException as exc:
            raise AppError(
                "ZHIHU_TIMEOUT",
                "知乎搜索超时，请稍后重试。",
                status_code=504,
            ) from exc
        except httpx.RequestError as exc:
            raise AppError(
                "ZHIHU_NETWORK_ERROR",
                "无法连接知乎搜索服务，请检查网络。",
                status_code=502,
            ) from exc

        if response.status_code in {401, 403}:
            raise AppError(
                "ZHIHU_AUTH_FAILED",
                "知乎搜索鉴权失败，请检查服务端 Access Secret。",
                status_code=502,
            )
        if response.status_code == 429:
            raise AppError(
                "ZHIHU_RATE_LIMITED",
                "知乎搜索暂时达到频率限制，请稍后再试。",
                status_code=429,
            )
        if response.status_code >= 500:
            raise AppError(
                "ZHIHU_UPSTREAM_ERROR",
                "知乎搜索服务暂时不可用，请稍后再试。",
                status_code=502,
            )
        if response.status_code >= 400:
            raise AppError(
                "ZHIHU_REQUEST_REJECTED",
                f"知乎搜索拒绝了请求（HTTP {response.status_code}）。",
                status_code=502,
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise AppError(
                "ZHIHU_INVALID_RESPONSE",
                "知乎搜索返回了无法解析的数据，请稍后重试。",
                status_code=502,
            ) from exc
        if not isinstance(body, dict):
            raise AppError(
                "ZHIHU_INVALID_RESPONSE",
                "知乎搜索返回了意外的数据格式，请稍后重试。",
                status_code=502,
            )

        code = body.get("Code")
        if code != 0:
            logger.warning(
                "zhihu search error code=%s status=%s query_chars=%d",
                code,
                response.status_code,
                len(query),
            )
            if code == 10001:
                raise AppError(
                    "ZHIHU_QUERY_INVALID",
                    "搜索关键词格式不正确，请调整后重试。",
                    status_code=400,
                )
            if code == 20001:
                raise AppError(
                    "ZHIHU_AUTH_FAILED",
                    "知乎搜索鉴权失败，请检查服务端 Access Secret。",
                    status_code=502,
                )
            if code == 30001:
                raise AppError(
                    "ZHIHU_RATE_LIMITED",
                    "知乎搜索暂时达到频率或额度限制，请稍后再试。",
                    status_code=429,
                )
            raise AppError(
                "ZHIHU_UPSTREAM_ERROR",
                "知乎搜索服务暂时不可用，请稍后再试。",
                status_code=502,
            )

        data = body.get("Data")
        if not isinstance(data, dict):
            raise AppError(
                "ZHIHU_INVALID_RESPONSE",
                "知乎搜索返回的数据缺少有效结果字段，请稍后重试。",
                status_code=502,
            )
        raw_items = data.get("Items")
        if not isinstance(raw_items, list):
            raise AppError(
                "ZHIHU_INVALID_RESPONSE",
                "知乎搜索返回的结果列表格式不正确，请稍后重试。",
                status_code=502,
            )
        items: list[ZhihuSearchItem] = []
        for raw in raw_items:
            if not isinstance(raw, dict):
                continue
            title = str(raw.get("Title") or "").strip()
            if not title:
                continue
            item_url = _normalize_zhihu_url(str(raw.get("Url") or ""))
            try:
                vote_up = int(raw.get("VoteUpCount") or 0)
            except (TypeError, ValueError):
                vote_up = 0
            edit_time = raw.get("EditTime")
            if not isinstance(edit_time, int):
                edit_time = None
            items.append(
                ZhihuSearchItem(
                    title=title[:300],
                    author=str(raw.get("AuthorName") or "")[:120],
                    url=item_url,
                    summary=str(raw.get("ContentText") or "")[:5000],
                    content_type=str(raw.get("ContentType") or "")[:40],
                    vote_up_count=max(0, vote_up),
                    edit_time=edit_time,
                    authority_level=(
                        str(raw.get("AuthorityLevel"))[:8]
                        if raw.get("AuthorityLevel") is not None
                        else None
                    ),
                )
            )

        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "zhihu search completed query_chars=%d count=%d results=%d duration_ms=%.1f",
            len(query),
            params["Count"],
            len(items),
            elapsed_ms,
        )
        return ZhihuSearchResult(
            items=items,
            mode="real",
            provider="知乎开放平台",
            label="知乎官方搜索",
        )
