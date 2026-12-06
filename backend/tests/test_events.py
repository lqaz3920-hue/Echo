from __future__ import annotations

from fastapi.testclient import TestClient

from tests.helpers import DEFAULT_EVENT, create_event, start_session


def test_event_crud_and_rule_based_self_card(client: TestClient) -> None:
    csrf, user_id = start_session(client)
    event = create_event(client, csrf)

    assert event["id"]
    assert event["title"] == DEFAULT_EVENT["title"]
    assert event["purpose"] == DEFAULT_EVENT["purpose"]
    assert event["feeling"] == DEFAULT_EVENT["feeling"]
    assert event["relationship_type"] == "友情"
    assert event["self_card"]["source"] == "rules"
    assert event["self_card"]["is_ai_generated"] is False
    assert event["self_card"]["label"] == "规则生成 · 非 AI 分析"
    assert "不是 AI 分析" in event["self_card"]["disclaimer"]
    assert event["self_card"]["prompts"]

    listed = client.get("/api/v1/events")
    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == event["id"]
    assert user_id  # 身份只来自会话，不以响应用户 id 作为后续输入

    detail = client.get(f"/api/v1/events/{event['id']}")
    assert detail.status_code == 200
    assert detail.json()["id"] == event["id"]

    updated = client.patch(
        f"/api/v1/events/{event['id']}",
        json={
            "title": "改过的标题",
            "feeling": "现在平静了一些。",
            "relationship_type": None,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert updated.status_code == 200
    updated_body = updated.json()
    assert updated_body["title"] == "改过的标题"
    assert updated_body["feeling"] == "现在平静了一些。"
    assert updated_body["relationship_type"] is None
    assert "改过的标题" in updated_body["self_card"]["summary"]

    deleted = client.delete(
        f"/api/v1/events/{event['id']}", headers={"X-CSRF-Token": csrf}
    )
    assert deleted.status_code == 204

    gone = client.get(f"/api/v1/events/{event['id']}")
    assert gone.status_code == 404
    assert gone.json()["error"]["code"] == "EVENT_NOT_FOUND"

    after = client.get("/api/v1/events").json()
    assert after["total"] == 0
    assert after["items"] == []


def test_events_require_session(second_client: TestClient) -> None:
    assert second_client.get("/api/v1/events").status_code == 401
    response = second_client.post("/api/v1/events", json={**DEFAULT_EVENT})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "SESSION_REQUIRED"


def test_relationship_type_is_optional(client: TestClient) -> None:
    csrf, _ = start_session(client)
    payload = {
        "title": "一次普通的疏远",
        "purpose": "想知道自己为什么在意",
        "feeling": "有点空",
    }
    response = client.post(
        "/api/v1/events", json=payload, headers={"X-CSRF-Token": csrf}
    )
    assert response.status_code == 201
    assert response.json()["relationship_type"] is None


def test_csrf_is_required_for_every_mutation(client: TestClient) -> None:
    csrf, _ = start_session(client)
    payload = {**DEFAULT_EVENT}

    missing = client.post("/api/v1/events", json=payload)
    assert missing.status_code == 403
    assert missing.json()["error"]["code"] == "CSRF_INVALID"

    wrong = client.post(
        "/api/v1/events",
        json=payload,
        headers={"X-CSRF-Token": "not-the-token"},
    )
    assert wrong.status_code == 403

    created = client.post(
        "/api/v1/events", json=payload, headers={"X-CSRF-Token": csrf}
    )
    assert created.status_code == 201
    event_id = created.json()["id"]

    patch_missing = client.patch(
        f"/api/v1/events/{event_id}", json={"title": "不应生效"}
    )
    assert patch_missing.status_code == 403

    delete_missing = client.delete(f"/api/v1/events/{event_id}")
    assert delete_missing.status_code == 403

    still_there = client.get(f"/api/v1/events/{event_id}")
    assert still_there.status_code == 200
    assert still_there.json()["title"] == DEFAULT_EVENT["title"]


def test_two_sessions_cannot_read_or_change_each_other(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    csrf_b, _ = start_session(second_client)
    event_a = create_event(client, csrf_a, title="A 的私人事件")

    list_b = second_client.get("/api/v1/events")
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    read_b = second_client.get(f"/api/v1/events/{event_a['id']}")
    assert read_b.status_code == 404

    patch_b = second_client.patch(
        f"/api/v1/events/{event_a['id']}",
        json={"title": "B 试图修改"},
        headers={"X-CSRF-Token": csrf_b},
    )
    assert patch_b.status_code == 404

    delete_b = second_client.delete(
        f"/api/v1/events/{event_a['id']}",
        headers={"X-CSRF-Token": csrf_b},
    )
    assert delete_b.status_code == 404

    # A 的事件仍然存在且未被修改
    read_a = client.get(f"/api/v1/events/{event_a['id']}")
    assert read_a.status_code == 200
    assert read_a.json()["title"] == "A 的私人事件"

    # B 即使拿到 A 的 CSRF 也无法修改 A 的事件
    patch_with_a_token = second_client.patch(
        f"/api/v1/events/{event_a['id']}",
        json={"title": "仍然不应生效"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert patch_with_a_token.status_code == 403


def test_payload_cannot_choose_owner_id(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    _, user_b_id = start_session(second_client)

    response = client.post(
        "/api/v1/events",
        json={**DEFAULT_EVENT, "owner_id": user_b_id},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert response.status_code == 201
    event_id = response.json()["id"]

    # 伪造的 owner_id 被忽略：A 能看到，B 看不到
    assert client.get(f"/api/v1/events/{event_id}").status_code == 200
    assert second_client.get(f"/api/v1/events/{event_id}").status_code == 404


def test_refresh_with_same_cookie_restores_events(
    client: TestClient, app_instance
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    cookies = dict(client.cookies)

    with TestClient(app_instance, base_url="http://testserver") as refreshed:
        refreshed.cookies.update(cookies)
        me = refreshed.get("/api/v1/me")
        assert me.status_code == 200

        listed = refreshed.get("/api/v1/events")
        assert listed.status_code == 200
        assert listed.json()["total"] == 1
        assert listed.json()["items"][0]["id"] == event["id"]


def test_validation_errors_do_not_echo_private_text(client: TestClient) -> None:
    csrf, _ = start_session(client)
    sentinel = "PRIVATE_SENTINEL_SHOULD_NOT_ECHO"
    response = client.post(
        "/api/v1/events",
        json={"title": "", "purpose": sentinel, "feeling": sentinel},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 422
    assert sentinel not in response.text
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_empty_patch_is_rejected(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    response = client.patch(
        f"/api/v1/events/{event['id']}",
        json={},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
