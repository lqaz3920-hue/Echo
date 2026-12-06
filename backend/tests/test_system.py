from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


def test_health_returns_ok_and_database_status(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["stage"] == 8
    assert body["checks"]["api"] == "ok"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["migration"] == "not_applied"
    assert "timestamp" in body


def test_meta_declares_stage_eight_scope(client: TestClient) -> None:
    response = client.get("/api/v1/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["project_name"] == "未完待续——在关系里，看见自己"
    assert body["stage"] == 8
    assert body["modes"]["llm"] in {"mock", "real"}
    assert body["modes"]["zhihu"] in {"mock", "real"}
    assert body["features"]["anonymous_session"] is True
    assert body["features"]["event_capsule"] is True
    assert body["features"]["csrf_protection"] is True
    assert body["features"]["narrative_editor"] is True
    assert body["features"]["llm_extraction"] is True
    assert body["features"]["llm_consent"] is True
    assert body["features"]["single_review"] is True
    assert body["features"]["hypotheses"] is True
    assert body["features"]["expression_check"] is True
    assert body["features"]["zhihu_search"] is True
    assert body["features"]["invite_flow"] is True
    assert body["features"]["diff_view"] is True
    assert body["features"]["experience_cards"] is True
    assert body["llm"]["mode"] == "mock"
    assert body["llm"]["model"] == "mock-rules-v1"
    assert body["llm"]["third_party"] is False
    assert body["llm"]["configured"] is True
    assert body["llm"]["max_output_tokens"] == 3000
    assert body["zhihu"]["mode"] == "mock"
    assert body["zhihu"]["configured"] is True
    assert body["zhihu"]["third_party"] is False
    assert body["storage"]["scope"] == "local_development_only"
    # 免责声明必须说明“公网可访问但仅接受虚构演示”，不能自称只在本地开发。
    assert any("评委体验" in item and "虚构" in item for item in body["disclaimers"])


def test_meta_never_returns_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-test-do-not-leak")
    monkeypatch.setenv("ZHIHU_ACCESS_SECRET", "zhihu-test-do-not-leak")
    monkeypatch.setenv("SESSION_SECRET", "session-test-do-not-leak")
    get_settings.cache_clear()

    with TestClient(create_app()) as test_client:
        response = test_client.get("/api/v1/meta")
        raw = response.text
        assert "sk-test-do-not-leak" not in raw
        assert "zhihu-test-do-not-leak" not in raw
        assert "session-test-do-not-leak" not in raw
        assert "api_key" not in raw.lower()
        assert "access_secret" not in raw.lower()

    get_settings.cache_clear()


def test_cors_allows_local_frontend(client: TestClient) -> None:
    origin = "http://localhost:5173"
    response = client.get("/api/v1/meta", headers={"Origin": origin})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == origin


def test_request_id_is_echoed(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "test-request-123"})
    assert response.status_code == 200
    assert response.headers.get("x-request-id") == "test-request-123"
    assert "x-process-time-ms" in response.headers


def test_invalid_request_id_is_replaced(client: TestClient) -> None:
    response = client.get(
        "/health", headers={"X-Request-ID": "bad id with spaces"}
    )
    assert response.status_code == 200
    request_id = response.headers.get("x-request-id")
    assert request_id
    assert request_id != "bad id with spaces"
    assert len(request_id) == 32


def test_api_responses_are_not_cacheable(client: TestClient) -> None:
    response = client.get("/api/v1/meta")
    assert response.headers.get("cache-control") == "no-store"
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-frame-options") == "DENY"


def test_unknown_api_path_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/not-a-real-route")
    assert response.status_code == 404
