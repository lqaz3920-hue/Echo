from __future__ import annotations

import json

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models import LongTermObservation, ZhihuSearchRun
from tests.helpers import create_event, start_session


def _draft(client: TestClient, csrf: str, event_id: str) -> dict:
    response = client.post(
        f"/api/v1/events/{event_id}/experience-cards/draft",
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _patch_card(
    client: TestClient, csrf: str, card_id: str, **values
) -> dict:
    response = client.patch(
        f"/api/v1/experience-cards/{card_id}",
        json=values,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _save_card(
    client: TestClient, csrf: str, card_id: str, allow_long_term: bool = False
) -> dict:
    response = client.post(
        f"/api/v1/experience-cards/{card_id}/save",
        json={"allow_long_term": allow_long_term},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text
    return response.json()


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


def _share(
    client: TestClient, csrf: str, event_id: str, **flags
) -> None:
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


def test_single_user_card_draft_edit_save_delete(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    narrative = client.put(
        f"/api/v1/events/{event['id']}/narrative",
        json={
            "content": (
                "周五晚上对方发消息说临时有事，取消了见面。"
                "我猜对方可能不太在意，但我不确定。"
            )
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert narrative.status_code == 200
    analysis = client.post(
        f"/api/v1/events/{event['id']}/analysis",
        json={"consent": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert analysis.status_code == 200

    card = _draft(client, csrf, event["id"])
    assert card["status"] == "draft"
    assert card["label"] == "规则草稿 · 非 AI 分析"
    assert card["is_ai_generated"] is False
    assert card["noticed"]

    edited = _patch_card(
        client,
        csrf,
        card["id"],
        noticed="用户编辑后的注意点",
        takeaway="我确认的收获",
        next_action="先问清楚，不急着下结论",
    )
    assert edited["field_sources"]["noticed"] == "user"
    assert edited["takeaway"] == "我确认的收获"

    saved = _save_card(client, csrf, card["id"], allow_long_term=True)
    assert saved["status"] == "saved"
    assert saved["saved_at"]
    assert saved["allow_long_term"] is True

    listed = client.get(
        f"/api/v1/events/{event['id']}/experience-cards"
    )
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1
    assert listed.json()["items"][0]["id"] == card["id"]

    assert client.delete(
        f"/api/v1/experience-cards/{card['id']}",
        headers={"X-CSRF-Token": csrf},
    ).status_code == 204
    listed = client.get(
        f"/api/v1/events/{event['id']}/experience-cards"
    ).json()
    assert listed["items"] == []


def test_card_isolation_and_participant_can_make_own_card(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])
    csrf_b, _ = start_session(second_client)
    _accept(second_client, csrf_b, token)

    card_a = _draft(client, csrf_a, event["id"])
    assert second_client.get(
        f"/api/v1/experience-cards/{card_a['id']}"
    ).status_code == 404

    card_b = _draft(second_client, csrf_b, event["id"])
    assert client.get(
        f"/api/v1/experience-cards/{card_b['id']}"
    ).status_code == 404

    assert client.get(
        f"/api/v1/events/{event['id']}/experience-cards"
    ).json()["items"][0]["id"] == card_a["id"]
    assert second_client.get(
        f"/api/v1/events/{event['id']}/experience-cards"
    ).json()["items"][0]["id"] == card_b["id"]


def test_shared_reference_is_current_only_and_invalidated_on_revoke(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])
    csrf_b, _ = start_session(second_client)
    _accept(second_client, csrf_b, token)
    response = second_client.put(
        f"/api/v1/events/{event['id']}/participant-narrative",
        json={"memory": "B 明确分享的虚构记忆"},
        headers={"X-CSRF-Token": csrf_b},
    )
    assert response.status_code == 200
    _share(second_client, csrf_b, event["id"], share_memory=True)

    own = client.put(
        f"/api/v1/events/{event['id']}/participant-narrative",
        json={"memory": "A 自己版本的虚构记忆"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert own.status_code == 200

    card = _draft(client, csrf_a, event["id"])
    updated = _patch_card(
        client, csrf_a, card["id"], shared_refs=["memory"]
    )
    assert updated["shared_refs"] == ["memory"]
    assert updated["shared_context"][0]["text"] == "B 明确分享的虚构记忆"

    saved = _save_card(client, csrf_a, card["id"])
    assert saved["shared_context"][0]["text"] == "B 明确分享的虚构记忆"

    revoke = second_client.delete(
        f"/api/v1/events/{event['id']}/sharing",
        headers={"X-CSRF-Token": csrf_b},
    )
    assert revoke.status_code == 204
    read = client.get(f"/api/v1/experience-cards/{card['id']}").json()
    assert read["shared_context"] == []
    assert "我记得的经过" in read["invalid_shared_refs"]
    assert "B 明确分享的虚构记忆" not in json.dumps(
        read, ensure_ascii=False
    )


def test_long_term_observation_requires_two_consented_cards_and_recomputes(
    client: TestClient,
) -> None:
    csrf, _ = start_session(client)

    def create_card(title: str, text: str, allow: bool) -> str:
        event = create_event(client, csrf, title=title)
        card = _draft(client, csrf, event["id"])
        _patch_card(
            client,
            csrf,
            card["id"],
            noticed=text,
            takeaway="这次先记下来。",
        )
        _save_card(client, csrf, card["id"], allow_long_term=allow)
        return card["id"]

    first = create_card("第一件事", "等待消息回复时很不安", True)
    observations = client.get("/api/v1/insights/observations")
    assert observations.status_code == 200
    assert observations.json()["items"] == []

    second = create_card("第二件事", "对方回复不明确，我会反复等待", True)
    create_card("第三件事", "这次没有允许长期观察", False)

    observations = client.get("/api/v1/insights/observations").json()
    observation = next(
        item
        for item in observations["items"]
        if item["theme_key"] == "reply_uncertainty"
    )
    assert observation["generated_by"] == "rules"
    assert observation["sample_count"] == 2
    assert {source["id"] for source in observation["source_cards"]} == {
        first,
        second,
    }
    assert "是否符合你的感受" in observation["text"]

    updated = client.patch(
        f"/api/v1/insights/observations/{observation['id']}",
        json={"status": "accepted"},
        headers={"X-CSRF-Token": csrf},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "accepted"

    assert client.delete(
        f"/api/v1/experience-cards/{first}",
        headers={"X-CSRF-Token": csrf},
    ).status_code == 204
    assert client.get("/api/v1/insights/observations").json()["items"] == []


def test_deleting_event_removes_stale_observations(client: TestClient) -> None:
    csrf, user_id = start_session(client)
    event_ids: list[str] = []
    for index in range(2):
        event = create_event(client, csrf, title=f"事件删除观察 {index}")
        card = _draft(client, csrf, event["id"])
        _patch_card(
            client,
            csrf,
            card["id"],
            noticed="等待消息回复让我不安",
        )
        _save_card(client, csrf, card["id"], allow_long_term=True)
        event_ids.append(event["id"])

    items = client.get("/api/v1/insights/observations").json()["items"]
    assert any(item["theme_key"] == "reply_uncertainty" for item in items)

    assert client.delete(
        f"/api/v1/events/{event_ids[0]}",
        headers={"X-CSRF-Token": csrf},
    ).status_code == 204

    db = client.app.state.testing_session()
    try:
        remaining = list(
            db.execute(
                select(LongTermObservation).where(
                    LongTermObservation.user_id == user_id,
                    LongTermObservation.theme_key == "reply_uncertainty",
                )
            ).scalars()
        )
    finally:
        db.close()
    assert remaining == []


def test_observation_can_be_dismissed(client: TestClient) -> None:
    csrf, _ = start_session(client)

    for index in range(2):
        event = create_event(client, csrf, title=f"观察删除 {index}")
        card = _draft(client, csrf, event["id"])
        _patch_card(
            client,
            csrf,
            card["id"],
            noticed="等待消息回复让我不安",
        )
        _save_card(client, csrf, card["id"], allow_long_term=True)

    observation = next(
        item
        for item in client.get("/api/v1/insights/observations").json()["items"]
        if item["theme_key"] == "reply_uncertainty"
    )
    assert client.delete(
        f"/api/v1/insights/observations/{observation['id']}",
        headers={"X-CSRF-Token": csrf},
    ).status_code == 204
    remaining = client.get("/api/v1/insights/observations").json()["items"]
    assert not any(
        item["theme_key"] == "reply_uncertainty" for item in remaining
    )


def test_zhihu_reference_requires_real_run_and_can_be_removed(
    client: TestClient,
) -> None:
    csrf, user_id = start_session(client)
    event = create_event(client, csrf)
    db = client.app.state.testing_session()
    try:
        db.add(
            ZhihuSearchRun(
                event_id=event["id"],
                user_id=user_id,
                query_scrubbed="公开主题",
                results_json=json.dumps(
                    [
                        {
                            "title": "一条真实知乎回答",
                            "author": "作者",
                            "url": "https://www.zhihu.com/answer/1",
                            "summary": "摘要",
                            "content_type": "Answer",
                        }
                    ],
                    ensure_ascii=False,
                ),
                mode="real",
                provider="知乎开放平台",
                result_count=1,
            )
        )
        db.commit()
    finally:
        db.close()

    response = client.post(
        f"/api/v1/events/{event['id']}/zhihu-references",
        json={
            "title": "一条真实知乎回答",
            "url": "https://www.zhihu.com/answer/1",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 201, response.text
    ref = response.json()
    assert ref["author"] == "作者"
    assert ref["mode"] == "real"

    listed = client.get(
        f"/api/v1/events/{event['id']}/zhihu-references"
    ).json()
    assert len(listed["items"]) == 1

    assert client.delete(
        f"/api/v1/zhihu-references/{ref['id']}",
        headers={"X-CSRF-Token": csrf},
    ).status_code == 204
    assert client.get(
        f"/api/v1/events/{event['id']}/zhihu-references"
    ).json()["items"] == []
