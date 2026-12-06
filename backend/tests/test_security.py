from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.responses import Response

from app.core.config import Settings
from app.core.security import set_session_cookie
from tests.helpers import DEFAULT_EVENT, create_event, start_session


PRODUCTION_APIS = {
    "llm_mode": "real",
    "llm_api_key": "test-model-key",
    "zhihu_mode": "real",
    "zhihu_access_secret": "test-zhihu-secret",
    "llm_free_only_confirmed": True,
    "zhihu_free_only_confirmed": True,
    "preview_call_ledger": "external-calls.sqlite3",
    "preview_llm_call_limit": 2,
    "preview_zhihu_call_limit": 2,
}


def test_production_settings_force_secure_cookie_and_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            debug=False,
            cookie_secure=False,
            session_secret="x" * 48,
        )

    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            debug=True,
            cookie_secure=True,
            session_secret="x" * 48,
        )

    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            debug=False,
            cookie_secure=True,
            session_secret="",
        )

    production = Settings(
        app_env="production",
        debug=False,
        cookie_secure=True,
        session_secret="x" * 48,
        **PRODUCTION_APIS,
    )
    assert production.effective_cookie_secure is True

    development = Settings(
        app_env="development",
        debug=True,
        cookie_secure=False,
        session_secret="",
    )
    assert development.effective_cookie_secure is False


def test_production_cookie_has_secure_flag() -> None:
    production = Settings(
        app_env="production",
        debug=False,
        cookie_secure=True,
        session_secret="x" * 48,
        **PRODUCTION_APIS,
    )
    response = Response()
    set_session_cookie(response, "test-token", production)
    header = response.headers["set-cookie"]
    assert "Secure" in header
    assert "HttpOnly" in header
    assert "SameSite=lax" in header


def test_cloud_database_url_can_supply_the_production_call_ledger() -> None:
    settings = Settings(
        app_env="production",
        debug=False,
        cookie_secure=True,
        session_secret="x" * 48,
        database_url="postgresql://example.test/preview",
        **{**PRODUCTION_APIS, "preview_call_ledger": None},
    )
    assert settings.database_url == "postgresql+psycopg://example.test/preview"


@pytest.mark.parametrize(
    "override",
    [
        {"llm_mode": "mock"},
        {"zhihu_mode": "mock"},
        {"llm_api_key": ""},
        {"zhihu_free_only_confirmed": False},
        {"preview_zhihu_call_limit": 0},
        {"llm_base_url": "https://token-plan.example.test/v1"},
    ],
)
def test_production_rejects_incomplete_real_api_configuration(override) -> None:
    with pytest.raises(ValidationError) as failure:
        Settings(
            app_env="production",
            debug=False,
            cookie_secure=True,
            session_secret="x" * 48,
            **{**PRODUCTION_APIS, **override},
        )
    assert PRODUCTION_APIS["zhihu_access_secret"] not in str(failure.value)


def test_untrusted_origin_cannot_mutate(client: TestClient) -> None:
    csrf, _ = start_session(client)
    payload = {**DEFAULT_EVENT}

    rejected = client.post(
        "/api/v1/events",
        json=payload,
        headers={
            "X-CSRF-Token": csrf,
            "Origin": "http://evil.example",
        },
    )
    assert rejected.status_code == 403
    assert rejected.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"

    accepted = client.post(
        "/api/v1/events",
        json=payload,
        headers={
            "X-CSRF-Token": csrf,
            "Origin": "http://localhost:5173",
        },
    )
    assert accepted.status_code == 201


def test_cross_site_session_creation_is_rejected(
    second_client: TestClient,
) -> None:
    response = second_client.post(
        "/api/v1/session", headers={"Origin": "http://evil.example"}
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"


def test_logs_do_not_contain_private_text_or_credentials(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    csrf, _ = start_session(client)
    session_token = client.cookies.get("ur_session")
    assert session_token

    title = "PRIVATE_TITLE_LOG_SENTINEL"
    purpose = "PRIVATE_PURPOSE_LOG_SENTINEL"
    feeling = "PRIVATE_FEELING_LOG_SENTINEL"
    create_event(client, csrf, title=title, purpose=purpose, feeling=feeling)

    logs = caplog.text
    assert title not in logs
    assert purpose not in logs
    assert feeling not in logs
    assert csrf not in logs
    assert session_token not in logs
