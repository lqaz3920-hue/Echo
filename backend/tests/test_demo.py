from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.db.models import EventParticipant, ParticipantNarrative
from tests.helpers import create_event, start_session


def test_release_rejects_seeded_results_but_keeps_the_follow_up_case(client, monkeypatch):
    monkeypatch.setenv("DEMO_SEEDED_RESULTS", "false")
    get_settings.cache_clear()
    csrf, _ = start_session(client)
    headers = {"X-CSRF-Token": csrf}
    meta = client.get("/api/v1/meta").json()
    assert meta["modes"]["demo"] is True
    assert meta["features"]["demo_seeded_results"] is False
    fixture = client.post("/api/v1/demo/seed", json={"variant": "candidate"}, headers=headers)
    assert fixture.status_code == 403
    assert fixture.json()["error"]["code"] == "DEMO_SEEDED_RESULTS_DISABLED"

    event = {"title": "虚构续篇", "purpose": "练习核对事情", "feeling": "意外"}
    follow_up_url = "/api/v1/demo/events?case=follow_up"
    first = client.post(follow_up_url, json=event, headers=headers)
    assert first.status_code == 201
    assert first.json()["demo_case"] == "follow_up"
    event_id = first.json()["id"]
    assert client.post(follow_up_url, json=event, headers=headers).json()["id"] == event_id
    assert client.get(f"/api/v1/events/{event_id}/analysis").json()["run"] is None
    assert client.get(f"/api/v1/events/{event_id}/hypotheses").json()["run"] is None


def test_guided_demo_partner_is_isolated_and_shares_only_confirmed_fields(
    client: TestClient, second_client: TestClient
) -> None:
    csrf, _ = start_session(client)
    headers = {"X-CSRF-Token": csrf}
    demo = client.post(
        "/api/v1/demo/events",
        json={"title": "演示约定", "purpose": "理解取消", "feeling": "失落"},
        headers=headers,
    )
    assert demo.status_code == 201, demo.text
    assert demo.json()["demo_case"] == "guided"
    event_id = demo.json()["id"]
    event_path = f"/api/v1/events/{event_id}"
    assert client.put(
        f"{event_path}/narrative",
        json={"content": "我和朋友约好周六下午见面，她临时取消了，我不知道为什么。"},
        headers=headers,
    ).status_code == 200
    assert client.post(
        f"{event_path}/hypotheses", json={"consent": True}, headers=headers
    ).status_code == 200
    normal_id = create_event(client, csrf)["id"]

    def invite_for(eid: str) -> str:
        response = client.post(f"/api/v1/events/{eid}/invite", json={}, headers=headers)
        assert response.status_code == 201, response.text
        return response.json()["token"]

    outside_token = invite_for(normal_id)
    path = f"/api/v1/demo/events/{event_id}/partner"
    assert client.post(path, json={"token": outside_token}, headers=headers).status_code == 404
    assert client.post(
        f"/api/v1/demo/events/{normal_id}/partner", json={"token": outside_token}, headers=headers
    ).status_code == 403
    token = invite_for(event_id)
    other_csrf, _ = start_session(second_client)
    assert second_client.post(
        path, json={"token": token}, headers={"X-CSRF-Token": other_csrf}
    ).status_code == 404
    assert client.post(path, json={"token": token}, headers=headers).status_code == 200
    together = f"{event_path}/together"
    joined = client.get(together).json()
    assert joined["demo_partner_example"]["hope"]
    assert joined["partner_shared"] is None
    assert client.put(
        f"{event_path}/participant-narrative",
        json={"memory": "见面取消了。"},
        headers=headers,
    ).status_code == 200
    response = client.put(f"{path}/sharing", json={"share_memory": True}, headers=headers)
    assert response.status_code == 200, response.text
    published = response.json()["partner_shared"]
    assert published["memory"] == joined["demo_partner_example"]["memory"]
    assert all(published[field] is None for field in ["known_info", "feelings", "hope"])
    comparison = client.get(f"{event_path}/understanding").json()
    assert comparison["status"] == "ready"
    assert comparison["card"]["hypothesis_name"] == "当时出现了你不知道的压力"
    assert client.put(f"{path}/sharing", json={}, headers=headers).status_code == 200
    assert client.get(together).json()["partner_shared"] is None


def _seed(client: TestClient, csrf: str, variant: str) -> dict:
    response = client.post(
        "/api/v1/demo/seed",
        json={"variant": variant},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_demo_seed_candidate_is_isolated_and_idempotent(
    client: TestClient, second_client: TestClient
) -> None:
    csrf, _ = start_session(client)
    seed = _seed(client, csrf, "candidate")
    assert seed["label"].startswith("预置虚构演示")
    assert seed["variant"] == "candidate"

    again = _seed(client, csrf, "candidate")
    assert again["event_id"] == seed["event_id"]
    events = client.get("/api/v1/events").json()
    assert events["total"] == 1

    diff = client.get(
        f"/api/v1/events/{seed['event_id']}/diff"
    ).json()
    assert diff["status"] == "ready"
    assert diff["partner_content_locked"] is False
    assert any(
        field["participant_text"] for field in diff["fields"]
    )

    insight = client.get(
        f"/api/v1/events/{seed['event_id']}/understanding"
    ).json()
    assert insight["status"] == "ready"
    assert insight["card"]["hypothesis_name"] == (
        "对方遇到了临时困难，来不及解释。"
    )
    assert "家里突然有急事" in insight["card"]["partner_text"]

    # 另一个会话看不到这个演示事件
    csrf_b, _ = start_session(second_client)
    assert second_client.get(
        f"/api/v1/events/{seed['event_id']}/diff"
    ).status_code == 404
    other = _seed(second_client, csrf_b, "candidate")
    assert other["event_id"] != seed["event_id"]


def test_demo_seed_insufficient_has_no_card(
    client: TestClient,
) -> None:
    csrf, _ = start_session(client)
    seed = _seed(client, csrf, "insufficient")
    insight = client.get(
        f"/api/v1/events/{seed['event_id']}/understanding"
    ).json()
    assert insight["status"] == "insufficient"
    assert insight["card"] is None
    assert "还不足以关联" in insight["message"]


def test_demo_seed_requires_csrf(client: TestClient) -> None:
    start_session(client)
    response = client.post(
        "/api/v1/demo/seed", json={"variant": "candidate"}
    )
    assert response.status_code == 403


def test_deleting_demo_event_cascades_records(
    client: TestClient, second_client: TestClient
) -> None:
    csrf, _ = start_session(client)
    seed = _seed(client, csrf, "candidate")
    eid = seed["event_id"]
    csrf_b, _ = start_session(second_client)
    other = _seed(second_client, csrf_b, "candidate")
    assert second_client.get(
        f"/api/v1/events/{other['event_id']}/diff"
    ).status_code == 200
    assert client.delete(
        f"/api/v1/events/{eid}",
        headers={"X-CSRF-Token": csrf},
    ).status_code == 204
    assert second_client.get(
        f"/api/v1/events/{other['event_id']}/diff"
    ).status_code == 200
    db = client.app.state.testing_session()
    try:
        assert db.execute(
            select(EventParticipant).where(
                EventParticipant.event_id == eid
            )
        ).scalars().all() == []
        assert db.execute(
            select(ParticipantNarrative).where(
                ParticipantNarrative.event_id == eid
            )
        ).scalars().all() == []
    finally:
        db.close()
