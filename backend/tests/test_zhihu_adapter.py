from __future__ import annotations

import asyncio

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.zhihu.http_client import HttpZhihuSearchClient


def make_settings(**overrides) -> Settings:
    values = {
        "app_env": "test",
        "debug": True,
        "cookie_secure": False,
        "session_secret": "x" * 48,
        "zhihu_mode": "real",
        "zhihu_access_secret": "test-zhihu-secret-not-real",
        "zhihu_api_base": "https://developer.zhihu.com",
        "zhihu_timeout_seconds": 5,
    }
    values.update(overrides)
    return Settings(**values)


def run_search(handler, query: str = "朋友临时取消约定", settings=None):
    async def runner():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http_client:
            client = HttpZhihuSearchClient(
                settings or make_settings(), http_client=http_client
            )
            return await client.search(query, 3)

    return asyncio.run(runner())


def test_real_zhihu_search_parses_fields() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer test-zhihu-secret-not-real"
        assert request.headers["x-request-timestamp"]
        return httpx.Response(
            200,
            json={
                "Code": 0,
                "Message": "success",
                "Data": {
                    "HasMore": False,
                    "Items": [
                        {
                            "Title": "真实标题",
                            "ContentType": "Answer",
                            "ContentText": "真实摘要",
                            "Url": "https://www.zhihu.com/answer/1",
                            "AuthorName": "真实作者",
                            "VoteUpCount": 12,
                            "EditTime": 1790000000,
                            "AuthorityLevel": "3",
                        },
                        {
                            "Title": "无链接结果",
                            "ContentType": "Article",
                            "ContentText": "摘要",
                            "Url": "",
                            "AuthorName": "",
                            "VoteUpCount": 0,
                        },
                    ],
                },
            },
        )

    result = run_search(handler)
    assert result.mode == "real"
    assert result.label == "知乎官方搜索"
    assert len(result.items) == 2
    assert result.items[0].title == "真实标题"
    assert result.items[0].author == "真实作者"
    assert result.items[0].url == "https://www.zhihu.com/answer/1"
    assert result.items[1].url is None
    assert result.items[1].author == ""


def test_real_zhihu_search_rejects_non_zhihu_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "Code": 0,
                "Message": "success",
                "Data": {
                    "HasMore": False,
                    "Items": [
                        {
                            "Title": "外部链接",
                            "ContentType": "Article",
                            "ContentText": "摘要",
                            "Url": "https://evil.example/phish",
                            "AuthorName": "作者",
                        },
                        {
                            "Title": "知乎链接",
                            "ContentType": "Article",
                            "ContentText": "摘要",
                            "Url": "https://zhuanlan.zhihu.com/p/1",
                            "AuthorName": "作者",
                        },
                        {
                            "Title": "非 HTTPS 链接",
                            "ContentType": "Article",
                            "ContentText": "摘要",
                            "Url": "http://www.zhihu.com/question/1",
                            "AuthorName": "作者",
                        },
                    ],
                },
            },
        )

    result = run_search(handler)
    assert len(result.items) == 3
    assert result.items[0].url is None
    assert result.items[1].url == "https://zhuanlan.zhihu.com/p/1"
    assert result.items[2].url is None


def test_real_zhihu_search_auth_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"Code": 20001, "Message": "auth"})

    with pytest.raises(AppError) as raised:
        run_search(handler)
    assert raised.value.code == "ZHIHU_AUTH_FAILED"


def test_real_zhihu_search_rate_limit_code() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"Code": 30001, "Message": "rate limit"})

    with pytest.raises(AppError) as raised:
        run_search(handler)
    assert raised.value.code == "ZHIHU_RATE_LIMITED"


def test_real_zhihu_search_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("simulated timeout", request=request)

    with pytest.raises(AppError) as raised:
        run_search(handler)
    assert raised.value.code == "ZHIHU_TIMEOUT"


def test_real_zhihu_search_empty_results_is_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "Code": 0,
                "Message": "success",
                "Data": {"HasMore": False, "Items": []},
            },
        )

    result = run_search(handler)
    assert result.items == []
    assert result.mode == "real"


@pytest.mark.parametrize(
    ("remaining", "code"),
    [(0, "ZHIHU_FREE_QUOTA_EMPTY"), (None, "ZHIHU_FREE_QUOTA_UNKNOWN")],
)
def test_public_preview_blocks_search_without_verified_free_quota(tmp_path, remaining, code):
    settings = make_settings(
        preview_call_ledger=tmp_path / "calls.sqlite3",
        preview_zhihu_call_limit=2,
    )

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/quota"
        assert request.url.params["APIIDs"] == "zhihu_search"
        return httpx.Response(
            200,
            json={"Code": 0, "Data": [{"APIID": "zhihu_search", "RemainingQuota": remaining}]},
        )

    with pytest.raises(AppError) as blocked:
        run_search(handler, settings=settings)
    assert blocked.value.code == code


def test_public_preview_caps_search_even_when_free_quota_remains(tmp_path) -> None:
    settings = make_settings(
        preview_call_ledger=tmp_path / "calls.sqlite3",
        preview_zhihu_call_limit=1,
    )
    searches = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/quota":
            return httpx.Response(
                200, json={"Code": 0, "Data": [{"APIID": "zhihu_search", "RemainingQuota": 5000}]}
            )
        searches.append(request)
        return httpx.Response(200, json={"Code": 0, "Data": {"HasMore": False, "Items": []}})

    assert run_search(handler, settings=settings).mode == "real"
    with pytest.raises(AppError) as blocked:
        run_search(handler, settings=settings)
    assert blocked.value.code == "PREVIEW_QUOTA_EXHAUSTED"
    assert len(searches) == 1


def test_real_zhihu_search_invalid_shape_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"Code": 0, "Message": "success", "Data": []},
        )

    with pytest.raises(AppError) as raised:
        run_search(handler)
    assert raised.value.code == "ZHIHU_INVALID_RESPONSE"


def test_real_zhihu_search_missing_items_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"Code": 0, "Message": "success", "Data": {"HasMore": False}},
        )

    with pytest.raises(AppError) as raised:
        run_search(handler)
    assert raised.value.code == "ZHIHU_INVALID_RESPONSE"


def test_real_zhihu_missing_secret_is_not_configured() -> None:
    async def runner():
        client = HttpZhihuSearchClient(make_settings(zhihu_access_secret=""))
        return await client.search("测试", 3)

    with pytest.raises(AppError) as raised:
        asyncio.run(runner())
    assert raised.value.code == "ZHIHU_NOT_CONFIGURED"
    assert raised.value.status_code == 503
