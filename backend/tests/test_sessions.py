from __future__ import annotations

from fastapi.testclient import TestClient

from tests.helpers import start_session


def test_anonymous_session_sets_secure_cookie_flags(client: TestClient) -> None:
    response = client.post("/api/v1/session")
    assert response.status_code == 200
    body = response.json()

    assert body["user"]["id"]
    assert body["user"]["display_name"] == "匿名访客"
    assert len(body["csrf_token"]) == 64
    assert body["session"]["anonymous"] is True
    assert body["session"]["cookie_secure"] is False
    assert body["limits"]["recoverable_after_browser_clear"] is False
    assert body["limits"]["recoverable_after_device_change"] is False
    assert body["limits"]["local_development_only"] is True
    assert any("清除浏览器数据" in item for item in body["notices"])

    set_cookie = response.headers.get("set-cookie", "")
    assert "ur_session=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie
    assert "Secure" not in set_cookie  # 本地开发为 false，生产会有校验强制为 true

    me = client.get("/api/v1/me")
    assert me.status_code == 200
    assert me.json()["user"]["id"] == body["user"]["id"]
    assert me.json()["csrf_token"] == body["csrf_token"]


def test_reusing_session_cookie_keeps_same_user(client: TestClient) -> None:
    first = client.post("/api/v1/session").json()
    second = client.post("/api/v1/session").json()
    assert first["user"]["id"] == second["user"]["id"]
    assert first["csrf_token"] == second["csrf_token"]


def test_me_requires_session(second_client: TestClient) -> None:
    response = second_client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "SESSION_REQUIRED"


def test_logout_requires_csrf_and_revokes_session(client: TestClient) -> None:
    csrf, _ = start_session(client)

    missing = client.post("/api/v1/session/logout")
    assert missing.status_code == 403
    assert missing.json()["error"]["code"] == "CSRF_INVALID"

    wrong = client.post(
        "/api/v1/session/logout", headers={"X-CSRF-Token": "wrong-token"}
    )
    assert wrong.status_code == 403

    ok = client.post(
        "/api/v1/session/logout", headers={"X-CSRF-Token": csrf}
    )
    assert ok.status_code == 200
    assert ok.json()["ok"] is True

    me = client.get("/api/v1/me")
    assert me.status_code == 401


def test_csrf_token_is_bound_to_one_session(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    csrf_b, _ = start_session(second_client)
    assert csrf_a != csrf_b

    payload = {
        "title": "只属于 B 的事件",
        "purpose": "测试 CSRF 绑定",
        "feeling": "平静",
    }
    rejected = second_client.post(
        "/api/v1/events",
        json=payload,
        headers={"X-CSRF-Token": csrf_a},
    )
    assert rejected.status_code == 403
    assert rejected.json()["error"]["code"] == "CSRF_INVALID"

    accepted = second_client.post(
        "/api/v1/events",
        json=payload,
        headers={"X-CSRF-Token": csrf_b},
    )
    assert accepted.status_code == 201
