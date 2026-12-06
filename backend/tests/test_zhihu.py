from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from app.zhihu.cache import (
    _MAX_CACHE_ENTRIES,
    _cache,
    clear_cache,
    set_cached,
)
from app.zhihu.limits import clear_rate_limits
from app.zhihu.schemas import ZhihuSearchResult
from tests.helpers import create_event, start_session


@pytest.fixture(autouse=True)
def _clear_zhihu_cache():
    clear_cache()
    clear_rate_limits()
    yield
    clear_cache()
    clear_rate_limits()


def search(
    client: TestClient,
    csrf: str,
    event_id: str,
    query: str = "朋友临时取消约定 怎么理解",
    consent: bool = True,
):
    return client.post(
        f"/api/v1/events/{event_id}/zhihu-search",
        json={"query": query, "consent": consent},
        headers={"X-CSRF-Token": csrf},
    )


def test_scrub_removes_common_pii(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    response = client.post(
        f"/api/v1/events/{event['id']}/zhihu/scrub",
        json={
            "query": (
                "朋友临时取消约定 13800138000 test@example.com "
                "https://example.com/a 怎么理解"
            )
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["changed"] is True
    assert "13800138000" not in body["scrubbed_query"]
    assert "test@example.com" not in body["scrubbed_query"]
    assert "https://example.com" not in body["scrubbed_query"]
    assert "手机号" in body["removed"]
    assert "邮箱" in body["removed"]
    assert "链接" in body["removed"]
    assert body["warnings"]


def test_search_requires_consent_and_returns_mock_without_real_links(
    client: TestClient,
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)

    missing = search(client, csrf, event["id"], consent=False)
    assert missing.status_code == 400
    assert missing.json()["error"]["code"] == "ZHIHU_CONSENT_REQUIRED"

    missing_csrf = client.post(
        f"/api/v1/events/{event['id']}/zhihu-search",
        json={"query": "朋友临时取消约定", "consent": True},
    )
    assert missing_csrf.status_code == 403

    response = search(client, csrf, event["id"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "mock"
    assert body["label"] == "Mock 搜索结果 · 非真实知乎内容"
    assert body["query"] == "朋友临时取消约定 怎么理解"
    assert body["result_count"] >= 1
    assert body["zhihu_consent"] is True
    assert all(item["url"] is None for item in body["items"])
    assert all("Mock" in item["title"] for item in body["items"])

    fetched = client.get(f"/api/v1/events/{event['id']}/zhihu-search")
    assert fetched.status_code == 200
    assert fetched.json()["run_id"] == body["run_id"]
    assert fetched.json()["query"] == body["query"]


def test_search_uses_cache_and_scrubs_query(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    query = "朋友临时取消约定 13800138000 怎么理解"

    first = search(client, csrf, event["id"], query=query)
    assert first.status_code == 200
    first_body = first.json()
    assert "13800138000" not in first_body["query"]
    assert first_body["from_cache"] is False

    second = search(client, csrf, event["id"], query=query)
    assert second.status_code == 200
    second_body = second.json()
    assert second_body["from_cache"] is True
    assert second_body["query"] == first_body["query"]
    assert second_body["run_id"] != first_body["run_id"]


def test_search_is_isolated_and_consent_can_be_revoked(
    client: TestClient, second_client: TestClient
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    search(client, csrf, event["id"])

    start_session(second_client)
    assert (
        second_client.get(f"/api/v1/events/{event['id']}/zhihu-search").status_code
        == 404
    )

    revoked = client.delete(
        f"/api/v1/events/{event['id']}/zhihu-consent",
        headers={"X-CSRF-Token": csrf},
    )
    assert revoked.status_code == 204
    fetched = client.get(f"/api/v1/events/{event['id']}/zhihu-search").json()
    assert fetched["zhihu_consent"] is False
    rejected = search(client, csrf, event["id"], consent=False)
    assert rejected.status_code == 400


def test_search_logs_do_not_contain_query_text(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    sentinel = "PRIVATE_ZHIHU_SENTINEL_24680"
    response = search(client, csrf, event["id"], query=sentinel)
    assert response.status_code == 200
    assert sentinel not in caplog.text
    assert csrf not in caplog.text


def test_deleting_event_removes_search_history(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    search(client, csrf, event["id"])
    deleted = client.delete(
        f"/api/v1/events/{event['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert deleted.status_code == 204
    assert (
        client.get(f"/api/v1/events/{event['id']}/zhihu-search").status_code
        == 404
    )


def test_search_rate_limit_returns_clear_error(
    client: TestClient, second_client: TestClient
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    for index in range(6):
        response = search(client, csrf, event["id"], query=f"公开主题 {index}")
        assert response.status_code == 200, response.text

    blocked = search(client, csrf, event["id"], query="公开主题 6")
    assert blocked.status_code == 429
    body = blocked.json()
    assert body["error"]["code"] == "ZHIHU_RATE_LIMITED"
    assert body["error"]["details"]["retry_after_seconds"] >= 1

    other_csrf, _ = start_session(second_client)
    other_event = create_event(second_client, other_csrf)
    allowed = search(second_client, other_csrf, other_event["id"])
    assert allowed.status_code == 200


def test_zhihu_cache_is_bounded() -> None:
    clear_cache()
    result = ZhihuSearchResult(
        items=[],
        mode="mock",
        provider="test",
        label="test",
    )
    for index in range(_MAX_CACHE_ENTRIES + 20):
        set_cached(f"key-{index}", result, 60)
    assert len(_cache) <= _MAX_CACHE_ENTRIES
    clear_cache()
