from __future__ import annotations

from fastapi.testclient import TestClient

from tests.helpers import create_event, start_session


def _invite(client: TestClient, csrf: str, event_id: str) -> str:
    response = client.post(
        f"/api/v1/events/{event_id}/invite",
        json={"estimated_minutes": 15, "expires_in_days": 7},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 201, response.text
    return response.json()["token"]


def _accept(client: TestClient, csrf: str, token: str) -> None:
    response = client.post(
        "/api/v1/invites/accept",
        json={"token": token},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text


def _save(client: TestClient, csrf: str, event_id: str, **values) -> None:
    payload = {
        "memory": "",
        "known_info": "",
        "feelings": "",
        "hope": "",
        **values,
    }
    response = client.put(
        f"/api/v1/events/{event_id}/participant-narrative",
        json=payload,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text


def _share(client: TestClient, csrf: str, event_id: str, **flags) -> None:
    payload = {
        "share_memory": False,
        "share_known_info": False,
        "share_feelings": False,
        "share_hope": False,
        **flags,
    }
    response = client.put(
        f"/api/v1/events/{event_id}/sharing",
        json=payload,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text


def _diff(client: TestClient, event_id: str) -> dict:
    response = client.get(f"/api/v1/events/{event_id}/diff")
    assert response.status_code == 200, response.text
    return response.json()


def _setup(client: TestClient, second_client: TestClient):
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])
    csrf_b, _ = start_session(second_client)
    _accept(second_client, csrf_b, token)
    return csrf_a, csrf_b, event["id"]


def test_diff_no_shared_content(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _, event_id = _setup(client, second_client)
    _save(client, csrf_a, event_id, memory="A 私人记忆")
    _save(second_client, _, event_id, known_info="B 私人信息")

    diff = _diff(client, event_id)
    assert diff["generated_by"] == "rules"
    assert "非 AI" in diff["label"]
    assert diff["status"] == "no_shared"
    assert all(field["state"] == "neither" for field in diff["fields"])
    assert "A 私人记忆" not in str(diff)
    assert "B 私人信息" not in str(diff)


def test_diff_only_returns_authorized_fields_and_invalidates_on_change(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id = _setup(client, second_client)
    _save(
        client,
        csrf_a,
        event_id,
        memory="A 只愿意分享的记忆",
        known_info="A 不分享的信息",
        feelings="A 不分享的感受",
    )
    _save(
        second_client,
        csrf_b,
        event_id,
        known_info="B 愿意分享的信息",
        memory="B 不分享的记忆",
    )
    _share(client, csrf_a, event_id, share_memory=True)
    _share(second_client, csrf_b, event_id, share_known_info=True)

    diff = _diff(client, event_id)
    assert diff["status"] == "ready"
    fields = {field["key"]: field for field in diff["fields"]}
    assert fields["memory"]["state"] == "owner_only"
    assert fields["memory"]["owner_text"] == "A 只愿意分享的记忆"
    assert fields["known_info"]["state"] == "participant_only"
    assert fields["known_info"]["participant_text"] == "B 愿意分享的信息"
    assert fields["feelings"]["state"] == "neither"
    assert "A 不分享的信息" not in str(diff)
    assert "A 不分享的感受" not in str(diff)
    assert "B 不分享的记忆" not in str(diff)
    assert any(
        item["kind"] == "one_sided" for item in diff["observations"]
    )
    assert diff["open_questions"]

    _save(
        client,
        csrf_a,
        event_id,
        memory="A 修改后的记忆",
        known_info="A 不分享的信息",
        feelings="A 不分享的感受",
    )
    after_change = _diff(client, event_id)
    fields_after = {field["key"]: field for field in after_change["fields"]}
    assert fields_after["memory"]["owner_text"] is None
    assert fields_after["memory"]["state"] == "neither"
    assert "A 只愿意分享的记忆" not in str(after_change)

    _share(second_client, csrf_b, event_id)
    after_revoke = _diff(client, event_id)
    assert after_revoke["status"] == "no_shared"
    assert "B 愿意分享的信息" not in str(after_revoke)


def test_diff_both_shared_and_feeling_difference(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id = _setup(client, second_client)
    _save(
        client,
        csrf_a,
        event_id,
        memory="周五晚上对方发消息取消了见面。",
        feelings="失落，也有点生气。",
    )
    _save(
        second_client,
        csrf_b,
        event_id,
        memory="周五晚上对方发消息取消了见面。",
        feelings="意外，但也能理解。",
    )
    _share(
        client,
        csrf_a,
        event_id,
        share_memory=True,
        share_feelings=True,
    )
    _share(
        second_client,
        csrf_b,
        event_id,
        share_memory=True,
        share_feelings=True,
    )

    diff = _diff(client, event_id)
    assert diff["status"] == "ready"
    fields = {field["key"]: field for field in diff["fields"]}
    assert fields["memory"]["state"] == "both"
    assert fields["memory"]["exact_same"] is True
    assert fields["feelings"]["state"] == "both"
    assert fields["feelings"]["exact_same"] is False
    kinds = {item["kind"] for item in diff["observations"]}
    assert "both_shared" in kinds
    assert "feeling_difference" in kinds
    assert "different_wording" not in kinds
    assert any("感受" in question for question in diff["open_questions"])


def test_diff_after_participant_leaves_and_unauthorized_access(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id = _setup(client, second_client)
    _save(client, csrf_a, event_id, memory="A 分享")
    _save(second_client, csrf_b, event_id, memory="B 分享")
    _share(client, csrf_a, event_id, share_memory=True)
    _share(second_client, csrf_b, event_id, share_memory=True)

    assert _diff(second_client, event_id)["status"] == "ready"
    assert second_client.post(
        f"/api/v1/events/{event_id}/leave",
        headers={"X-CSRF-Token": csrf_b},
    ).status_code == 204

    assert second_client.get(f"/api/v1/events/{event_id}/diff").status_code == 404
    owner_diff = _diff(client, event_id)
    assert owner_diff["status"] == "partial"
    assert "B 分享" not in str(owner_diff)

    third = TestClient(client.app, base_url="http://testserver")
    with third:
        start_session(third)
        assert third.get(f"/api/v1/events/{event_id}/diff").status_code == 404
