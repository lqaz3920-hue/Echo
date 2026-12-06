from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.services import invites as invite_service
from tests.helpers import create_event, start_session


def _invite(client: TestClient, csrf: str, event_id: str) -> dict:
    response = client.post(
        f"/api/v1/events/{event_id}/invite",
        json={"estimated_minutes": 15, "expires_in_days": 7},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _accept(client: TestClient, csrf: str, token: str) -> dict:
    response = client.post(
        "/api/v1/invites/accept",
        json={"token": token},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _save_narrative(
    client: TestClient,
    csrf: str,
    event_id: str,
    **overrides,
) -> dict:
    payload = {
        "memory": "",
        "known_info": "",
        "feelings": "",
        "hope": "",
        **overrides,
    }
    response = client.put(
        f"/api/v1/events/{event_id}/participant-narrative",
        json=payload,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _share(client: TestClient, csrf: str, event_id: str, **flags) -> dict:
    response = client.put(
        f"/api/v1/events/{event_id}/sharing",
        json=flags,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_invite_accept_and_shared_scope(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    created = _invite(client, csrf_a, event["id"])
    token = created["token"]
    assert created["invite_path"].endswith(token)

    csrf_b, _ = start_session(second_client)
    preview = second_client.post(
        "/api/v1/invites/preview", json={"token": token}
    )
    assert preview.status_code == 200
    assert preview.json()["valid"] is True
    assert preview.json()["event_title"] == event["title"]
    assert "password" not in preview.text.lower()

    assert (
        second_client.get(f"/api/v1/events/{event['id']}/together").status_code
        == 404
    )
    assert (
        second_client.put(
            f"/api/v1/events/{event['id']}/participant-narrative",
            json={"memory": "不应成功"},
            headers={"X-CSRF-Token": csrf_b},
        ).status_code
        == 404
    )

    accepted = _accept(second_client, csrf_b, token)
    assert accepted["event_id"] == event["id"]

    _save_narrative(
        client,
        csrf_a,
        event["id"],
        memory="A 的私人记忆",
        known_info="A 当时知道的信息",
        feelings="A 的感受",
        hope="A 希望对方了解的内容",
    )
    _save_narrative(
        second_client,
        csrf_b,
        event["id"],
        memory="B 的私人记忆",
        known_info="B 当时知道的信息",
        feelings="B 的感受",
        hope="B 希望对方了解的内容",
    )

    together_a = client.get(f"/api/v1/events/{event['id']}/together")
    assert together_a.status_code == 200
    assert together_a.json()["role"] == "owner"
    assert together_a.json()["partner_shared"] is None
    assert "B 的私人记忆" not in together_a.text

    together_b = second_client.get(f"/api/v1/events/{event['id']}/together")
    assert together_b.status_code == 200
    assert together_b.json()["role"] == "participant"
    assert together_b.json()["partner_shared"] is None
    assert "A 的私人记忆" not in together_b.text

    _share(
        client,
        csrf_a,
        event["id"],
        share_memory=True,
        share_feelings=True,
    )
    _share(
        second_client,
        csrf_b,
        event["id"],
        share_known_info=True,
    )

    together_a = client.get(f"/api/v1/events/{event['id']}/together").json()
    assert together_a["partner_shared"]["known_info"] == "B 当时知道的信息"
    assert together_a["partner_shared"]["memory"] is None
    assert "B 的感受" not in str(together_a)

    together_b = second_client.get(
        f"/api/v1/events/{event['id']}/together"
    ).json()
    assert together_b["partner_shared"]["memory"] == "A 的私人记忆"
    assert together_b["partner_shared"]["feelings"] == "A 的感受"
    assert together_b["partner_shared"]["hope"] is None

    updated = _save_narrative(
        client,
        csrf_a,
        event["id"],
        memory="A 修改后的记忆",
        known_info="A 当时知道的信息",
        feelings="A 的感受",
        hope="A 希望对方了解的内容",
    )
    assert updated["share_memory"] is False
    assert updated["share_feelings"] is False
    assert updated["shared_at"] is None

    together_b = second_client.get(
        f"/api/v1/events/{event['id']}/together"
    ).json()
    assert together_b["partner_shared"] is None
    assert "A 修改后的记忆" not in str(together_b)


def test_invite_decline_keeps_single_user_flow(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])["token"]
    csrf_b, _ = start_session(second_client)

    declined = second_client.post(
        "/api/v1/invites/decline",
        json={"token": token},
        headers={"X-CSRF-Token": csrf_b},
    )
    assert declined.status_code == 204
    preview = second_client.post(
        "/api/v1/invites/preview", json={"token": token}
    ).json()
    assert preview["status"] == "declined"
    assert preview["valid"] is False

    assert second_client.post(
        "/api/v1/invites/accept",
        json={"token": token},
        headers={"X-CSRF-Token": csrf_b},
    ).status_code == 409

    assert client.get(f"/api/v1/events/{event['id']}").status_code == 200
    assert client.get(
        f"/api/v1/events/{event['id']}/narrative"
    ).status_code == 200


def test_invite_revoke_reuse_and_csrf(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    created = _invite(client, csrf_a, event["id"])
    old_token = created["token"]

    revoked = client.delete(
        f"/api/v1/events/{event['id']}/invite",
        headers={"X-CSRF-Token": csrf_a},
    )
    assert revoked.status_code == 204
    assert second_client.post(
        "/api/v1/invites/preview", json={"token": old_token}
    ).json()["status"] == "revoked"

    csrf_b, _ = start_session(second_client)
    assert second_client.post(
        "/api/v1/invites/accept",
        json={"token": old_token},
        headers={"X-CSRF-Token": csrf_b},
    ).status_code == 409

    new_invite = _invite(client, csrf_a, event["id"])
    assert new_invite["token"] != old_token
    no_csrf = second_client.post(
        "/api/v1/invites/accept",
        json={"token": new_invite["token"]},
    )
    assert no_csrf.status_code == 403

    assert client.post(
        "/api/v1/invites/accept",
        json={"token": new_invite["token"]},
        headers={"X-CSRF-Token": csrf_a},
    ).status_code == 400


def test_invite_expiry_is_reported(
    client: TestClient,
    second_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    token = client.post(
        f"/api/v1/events/{event['id']}/invite",
        json={"estimated_minutes": 15, "expires_in_days": 1},
        headers={"X-CSRF-Token": csrf},
    ).json()["token"]

    csrf_b, _ = start_session(second_client)
    future = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=3)
    monkeypatch.setattr(invite_service, "utcnow", lambda: future)

    preview = second_client.post(
        "/api/v1/invites/preview", json={"token": token}
    ).json()
    assert preview["status"] == "expired"
    assert preview["valid"] is False
    response = second_client.post(
        "/api/v1/invites/accept",
        json={"token": token},
        headers={"X-CSRF-Token": csrf_b},
    )
    assert response.status_code == 410
    assert response.json()["error"]["code"] == "INVITE_EXPIRED"


def test_one_active_participant_and_leave(
    client: TestClient,
    second_client: TestClient,
    app_instance,
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])["token"]
    csrf_b, _ = start_session(second_client)
    _accept(second_client, csrf_b, token)

    with TestClient(app_instance, base_url="http://testserver") as third:
        csrf_c, _ = start_session(third)
        assert third.post(
            "/api/v1/invites/accept",
            json={"token": token},
            headers={"X-CSRF-Token": csrf_c},
        ).status_code == 409

    left = second_client.post(
        f"/api/v1/events/{event['id']}/leave",
        headers={"X-CSRF-Token": csrf_b},
    )
    assert left.status_code == 204
    assert second_client.get(
        f"/api/v1/events/{event['id']}/together"
    ).status_code == 404
    assert client.get(f"/api/v1/events/{event['id']}").status_code == 200
    status = client.get(f"/api/v1/events/{event['id']}/invite").json()
    assert status["status"] == "left"
    assert status["participant_active"] is False
    _invite(client, csrf_a, event["id"])


def test_owner_can_end_shared_flow(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])["token"]
    csrf_b, _ = start_session(second_client)
    _accept(second_client, csrf_b, token)

    ended = client.post(
        f"/api/v1/events/{event['id']}/end-shared",
        headers={"X-CSRF-Token": csrf_a},
    )
    assert ended.status_code == 204
    assert second_client.get(
        f"/api/v1/events/{event['id']}/together"
    ).status_code == 404
    assert client.get(f"/api/v1/events/{event['id']}").status_code == 200


def test_guessed_ids_and_other_event_are_isolated(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    csrf_b, _ = start_session(second_client)

    assert second_client.get(
        f"/api/v1/events/{event['id']}/invite"
    ).status_code == 404
    assert second_client.get(
        f"/api/v1/events/{event['id']}/together"
    ).status_code == 404
    assert second_client.get(
        "/api/v1/events/does-not-exist/together"
    ).status_code == 404
    assert second_client.put(
        "/api/v1/events/does-not-exist/participant-narrative",
        json={"memory": "x"},
        headers={"X-CSRF-Token": csrf_b},
    ).status_code == 404


def test_invite_logs_do_not_contain_token_or_narrative(
    client: TestClient,
    second_client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level("INFO")
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])["token"]
    csrf_b, _ = start_session(second_client)
    _accept(second_client, csrf_b, token)

    sentinel = "PRIVATE_INVITE_SENTINEL_24680"
    _save_narrative(
        second_client,
        csrf_b,
        event["id"],
        memory=sentinel,
    )
    together = second_client.get(f"/api/v1/events/{event['id']}/together")
    assert together.status_code == 200

    assert token not in caplog.text
    assert sentinel not in caplog.text
    assert csrf_a not in caplog.text
    assert csrf_b not in caplog.text
    status_response = client.get(f"/api/v1/events/{event['id']}/invite")
    assert status_response.status_code == 200
    assert token not in status_response.text


def test_delete_event_cascades_invite(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])["token"]
    csrf_b, _ = start_session(second_client)
    _accept(second_client, csrf_b, token)

    assert client.delete(
        f"/api/v1/events/{event['id']}",
        headers={"X-CSRF-Token": csrf_a},
    ).status_code == 204
    assert second_client.get(
        f"/api/v1/events/{event['id']}/together"
    ).status_code == 404
    preview = second_client.post(
        "/api/v1/invites/preview", json={"token": token}
    ).json()
    assert preview["status"] == "not_found"
