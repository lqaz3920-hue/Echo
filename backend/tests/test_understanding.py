from __future__ import annotations

import json

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.models import Hypothesis, HypothesisRun
from tests.helpers import create_event, start_session


def _narrative(client: TestClient, csrf: str, event_id: str) -> None:
    response = client.put(
        f"/api/v1/events/{event_id}/narrative",
        json={
            "content": (
                "我们约好周末见面，但她当天取消了。我有点失落，"
                "猜测她可能没有把这次见面当回事。"
            )
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text


def _analysis(client: TestClient, csrf: str, event_id: str) -> None:
    response = client.post(
        f"/api/v1/events/{event_id}/analysis",
        json={"consent": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text


def _hypotheses(client: TestClient, csrf: str, event_id: str) -> None:
    response = client.post(
        f"/api/v1/events/{event_id}/hypotheses",
        json={"consent": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text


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


def _own_version(
    client: TestClient, csrf: str, event_id: str, memory: str
) -> None:
    response = client.put(
        f"/api/v1/events/{event_id}/participant-narrative",
        json={"memory": memory},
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


def _pair(
    client: TestClient, partner: TestClient
) -> tuple[str, str, str, str, str]:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])
    csrf_b, _ = start_session(partner)
    _accept(partner, csrf_b, token)
    return csrf_a, csrf_b, event["id"], token, event["title"]


def _replace_hypotheses(
    client: TestClient,
    event_id: str,
    user_id: str,
    entries: list[tuple[str, str]],
) -> None:
    db = client.app.state.testing_session()
    try:
        run = db.execute(
            select(HypothesisRun)
            .where(
                HypothesisRun.event_id == event_id,
                HypothesisRun.user_id == user_id,
            )
            .order_by(HypothesisRun.created_at.desc())
        ).scalars().first()
        assert run is not None
        items = list(
            db.execute(
                select(Hypothesis)
                .where(Hypothesis.run_id == run.id)
                .order_by(Hypothesis.order_index)
            ).scalars()
        )
        assert items
        for item, (name, description) in zip(items, entries):
            item.name = name
            item.description = description
            item.why_compatible = "与现有信息不矛盾，但还没有被确认。"
            item.missing_info = "对方当天具体发生了什么、是否愿意说明。"
            item.gentle_question = "如果你愿意，可以告诉我当时的情况吗？"
        for item in items[len(entries):]:
            item.name = "与本次核对无关的解释"
            item.description = "当前没有足够线索支持关联。"
            item.why_compatible = "不矛盾。"
            item.missing_info = "缺少信息。"
            item.gentle_question = "可以暂时不判断。"
        db.commit()
    finally:
        db.close()


def test_share_prefill_is_private_and_ai_draft_does_not_save(
    client: TestClient,
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    _narrative(client, csrf, event["id"])
    _analysis(client, csrf, event["id"])
    _hypotheses(client, csrf, event["id"])

    prefill = client.get(f"/api/v1/events/{event['id']}/share-prefill")
    assert prefill.status_code == 200
    body = prefill.json()
    assert body["exists"] is True
    assert body["narrative_excerpt"]
    assert body["items"]
    assert body["hypotheses"]
    assert "只有你自己能看到" in body["note"]

    together = client.get(f"/api/v1/events/{event['id']}/together").json()
    assert together["me"]["memory"] == ""
    assert together["partner_shared"] is None

    no_consent = client.post(
        f"/api/v1/events/{event['id']}/share-draft",
        json={"consent": False},
        headers={"X-CSRF-Token": csrf},
    )
    assert no_consent.status_code == 400

    response = client.post(
        f"/api/v1/events/{event['id']}/share-draft",
        json={"consent": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text
    draft = response.json()
    assert draft["mode"] == "mock"
    assert draft["is_ai_generated"] is False
    assert "Mock" in draft["label"]
    assert draft["share_draft_consent"] is True
    assert draft["memory"]

    after = client.get(f"/api/v1/events/{event['id']}/together").json()
    assert after["me"]["memory"] == ""
    assert after["me"]["shared_at"] is None


def test_partner_content_is_locked_until_own_version_saved(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id, _token, _title = _pair(
        client, second_client
    )
    _own_version(
        second_client, csrf_b, event_id, "B 分享的虚构记忆"
    )
    _share(second_client, csrf_b, event_id, share_memory=True)

    together = client.get(f"/api/v1/events/{event_id}/together").json()
    assert together["partner_shared"] is None
    assert together["partner_shared_available"] is True

    diff = client.get(f"/api/v1/events/{event_id}/diff").json()
    assert diff["partner_content_locked"] is True
    assert diff["has_own_version"] is False
    assert "B 分享的虚构记忆" not in json.dumps(diff, ensure_ascii=False)
    assert any("先保存你自己的版本" in item for item in diff["open_questions"])

    _own_version(client, csrf_a, event_id, "A 自己版本的虚构记忆")
    together = client.get(f"/api/v1/events/{event_id}/together").json()
    assert together["partner_shared"]["memory"] == "B 分享的虚构记忆"

    diff = client.get(f"/api/v1/events/{event_id}/diff").json()
    assert diff["partner_content_locked"] is False
    memory_field = next(
        field for field in diff["fields"] if field["key"] == "memory"
    )
    assert memory_field["participant_text"] == "B 分享的虚构记忆"


def test_understanding_card_binds_partner_text_and_expires_on_change(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id, _token, _title = _pair(
        client, second_client
    )
    _narrative(client, csrf_a, event_id)
    _analysis(client, csrf_a, event_id)
    _hypotheses(client, csrf_a, event_id)
    _replace_hypotheses(
        client,
        event_id,
        client.get("/api/v1/me").json()["user"]["id"],
        [
            (
                "对方遇到了临时困难，来不及解释。",
                "她可能被突发情况耽误，没来得及说明。",
            )
        ],
    )
    _own_version(client, csrf_a, event_id, "A 的版本")
    _own_version(
        second_client,
        csrf_b,
        event_id,
        "那天家里突然有急事，我很慌，只来得及临时取消，没来得及解释。",
    )
    _share(second_client, csrf_b, event_id, share_memory=True)

    before = client.get(f"/api/v1/events/{event_id}/understanding").json()
    assert before["status"] == "ready", before
    assert before["generated_by"] == "rules"
    assert before["card"]["partner_text"] == (
        "那天家里突然有急事，我很慌，只来得及临时取消，没来得及解释。"
    )
    assert "不代表这个解释已经成立" in before["card"]["basis"]

    saved = client.put(
        f"/api/v1/events/{event_id}/understanding",
        json={"decision": "unsure", "note": "我还需要再想想"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["decision"] == "unsure"
    assert saved.json()["note"] == "我还需要再想想"

    _own_version(
        second_client,
        csrf_b,
        event_id,
        "那天我加班到很晚，临时取消了见面。",
    )
    unshared_after_edit = client.get(
        f"/api/v1/events/{event_id}/understanding"
    ).json()
    assert unshared_after_edit["card"] is None
    assert "那天家里突然有急事" not in json.dumps(
        unshared_after_edit, ensure_ascii=False
    )
    _share(second_client, csrf_b, event_id, share_memory=True)

    stale = client.get(f"/api/v1/events/{event_id}/understanding").json()
    assert stale["stale"] is True
    assert stale["status"] == "stale"
    assert stale["card"] is None
    assert "那天家里突然有急事" not in json.dumps(
        stale, ensure_ascii=False
    )

    assert client.delete(
        f"/api/v1/events/{event_id}/understanding",
        headers={"X-CSRF-Token": csrf_a},
    ).status_code == 204
    cleared = client.get(f"/api/v1/events/{event_id}/understanding").json()
    assert cleared["decision"] is None


def test_hypothesis_reflections_are_private_and_reset_on_regeneration(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id, _token, _title = _pair(
        client, second_client
    )
    _narrative(client, csrf_a, event_id)
    _analysis(client, csrf_a, event_id)
    _hypotheses(client, csrf_a, event_id)
    _own_version(client, csrf_a, event_id, "A 的版本")
    _own_version(
        second_client,
        csrf_b,
        event_id,
        "那天家里突然有急事，我很慌，只来得及临时取消，没来得及解释。",
    )
    _share(second_client, csrf_b, event_id, share_memory=True)

    listing = client.get(
        f"/api/v1/events/{event_id}/hypothesis-reflections"
    ).json()
    assert listing["status"] == "ready"
    assert len(listing["items"]) >= 1
    target = listing["items"][0]["hypothesis"]["id"]

    saved = client.put(
        f"/api/v1/events/{event_id}/hypothesis-reflections/{target}",
        json={"decision": "more_understandable", "note": "这条更贴近"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["decision"] == "more_understandable"

    partner_view = second_client.get(
        f"/api/v1/events/{event_id}/hypothesis-reflections"
    ).json()
    assert partner_view["items"] == []
    assert "more_understandable" not in json.dumps(
        partner_view, ensure_ascii=False
    )

    _hypotheses(client, csrf_a, event_id)
    reset = client.get(
        f"/api/v1/events/{event_id}/hypothesis-reflections"
    ).json()
    assert all(item["decision"] is None for item in reset["items"])


def test_understanding_reports_insufficient_without_inventing(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id, _token, _title = _pair(
        client, second_client
    )
    _narrative(client, csrf_a, event_id)
    _analysis(client, csrf_a, event_id)
    _hypotheses(client, csrf_a, event_id)
    _own_version(client, csrf_a, event_id, "A 的版本")
    _own_version(second_client, csrf_b, event_id, "今天天气很好，我吃了面条。")
    _share(second_client, csrf_b, event_id, share_memory=True)

    result = client.get(
        f"/api/v1/events/{event_id}/understanding"
    ).json()
    assert result["status"] == "insufficient"
    assert result["card"] is None
    assert "还不足以关联" in result["message"]


def test_understanding_requires_hypotheses_and_own_version(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id, _token, _title = _pair(
        client, second_client
    )
    _narrative(client, csrf_a, event_id)
    _analysis(client, csrf_a, event_id)

    no_hypotheses = client.get(
        f"/api/v1/events/{event_id}/understanding"
    ).json()
    assert no_hypotheses["status"] == "no_hypotheses"

    _hypotheses(client, csrf_a, event_id)
    _own_version(
        second_client, csrf_b, event_id, "B 分享的虚构记忆"
    )
    _share(second_client, csrf_b, event_id, share_memory=True)

    no_own = client.get(
        f"/api/v1/events/{event_id}/understanding"
    ).json()
    assert no_own["status"] == "no_own_version"
    assert no_own["partner_shared_available"] is True


def test_revoked_share_invalidates_saved_understanding(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id, _token, _title = _pair(
        client, second_client
    )
    _narrative(client, csrf_a, event_id)
    _analysis(client, csrf_a, event_id)
    _hypotheses(client, csrf_a, event_id)
    _replace_hypotheses(
        client,
        event_id,
        client.get("/api/v1/me").json()["user"]["id"],
        [
            (
                "对方遇到了临时困难，来不及解释。",
                "她可能被突发情况耽误，没来得及说明。",
            )
        ],
    )
    _own_version(client, csrf_a, event_id, "A 的版本")
    _own_version(
        second_client,
        csrf_b,
        event_id,
        "那天家里突然有急事，只来得及临时取消，没来得及解释。",
    )
    _share(second_client, csrf_b, event_id, share_memory=True)

    saved = client.put(
        f"/api/v1/events/{event_id}/understanding",
        json={"decision": "adjust", "note": ""},
        headers={"X-CSRF-Token": csrf_a},
    ).json()
    assert saved["status"] == "ready"

    assert second_client.delete(
        f"/api/v1/events/{event_id}/sharing",
        headers={"X-CSRF-Token": csrf_b},
    ).status_code == 204

    after = client.get(
        f"/api/v1/events/{event_id}/understanding"
    ).json()
    assert after["status"] == "stale"
    assert after["card"] is None
    assert "家里突然有急事" not in json.dumps(after, ensure_ascii=False)
    assert after["decision"] == "adjust"


def _prepare_understanding(
    client: TestClient,
    partner_client: TestClient,
    hypothesis: str,
    hypothesis_desc: str,
    partner_memory: str,
) -> tuple[str, str, str]:
    csrf_a, csrf_b, event_id, _token, _title = _pair(
        client, partner_client
    )
    _narrative(client, csrf_a, event_id)
    _analysis(client, csrf_a, event_id)
    _hypotheses(client, csrf_a, event_id)
    user_id = client.get("/api/v1/me").json()["user"]["id"]
    _replace_hypotheses(
        client,
        event_id,
        user_id,
        [(hypothesis, hypothesis_desc)],
    )
    _own_version(client, csrf_a, event_id, "A 的版本")
    _own_version(partner_client, csrf_b, event_id, partner_memory)
    _share(partner_client, csrf_b, event_id, share_memory=True)
    return csrf_a, csrf_b, event_id


def test_rules_find_direct_and_rephrased_new_information(
    client: TestClient, second_client: TestClient
) -> None:
    direct_memory = (
        "那天家里突然有急事，我很慌，只来得及取消，没来得及解释。"
    )
    _csrf_a, _csrf_b, direct_id = _prepare_understanding(
        client,
        second_client,
        "对方遇到了临时困难，来不及解释。",
        "她可能被突发情况耽误，没来得及说明。",
        direct_memory,
    )
    direct = client.get(
        f"/api/v1/events/{direct_id}/understanding"
    ).json()
    assert direct["status"] == "ready"
    assert direct["card"]["partner_text"] == direct_memory
    assert "突发状况" in direct["card"]["basis"]
    assert "沟通中断" in direct["card"]["basis"]
    assert "已经证明" not in direct["card"]["basis"]
    assert "证实了" not in direct["card"]["basis"]

    rephrased_memory = (
        "父亲突然住院，我一直在医院，晚上才想起来回复消息。"
    )
    _csrf_c, _csrf_d, rephrased_id = _prepare_understanding(
        client,
        second_client,
        "对方遇到了临时困难，来不及解释。",
        "她可能被突发情况耽误，没来得及说明。",
        rephrased_memory,
    )
    rephrased = client.get(
        f"/api/v1/events/{rephrased_id}/understanding"
    ).json()
    assert rephrased["status"] == "ready"
    assert rephrased["card"]["partner_text"] == rephrased_memory
    assert "突发状况" in rephrased["card"]["basis"]
    assert "沟通中断" in rephrased["card"]["basis"]


def test_decision_requires_the_candidate_the_user_reviewed(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id = _prepare_understanding(
        client,
        second_client,
        "对方遇到了临时困难，来不及解释。",
        "她可能被突发情况耽误，没来得及说明。",
        "那天家里突然有急事，只来得及取消，没来得及解释。",
    )
    endpoint = f"/api/v1/events/{event_id}/understanding"
    previous = client.get(endpoint).json()
    assert previous["status"] == "ready" and previous["revision"]

    _own_version(second_client, csrf_b, event_id, "那天家里突然有急事，没来得及说明原因，只能取消见面。")
    _share(second_client, csrf_b, event_id, share_memory=True)
    fresh = client.get(endpoint).json()
    assert fresh["status"] == "ready"
    assert fresh["revision"] != previous["revision"]

    headers = {"X-CSRF-Token": csrf_a}
    obsolete = client.put(endpoint, headers=headers, json={
        "decision": "unsure", "expected_revision": previous["revision"],
    })
    assert obsolete.status_code == 409
    assert obsolete.json()["error"]["code"] == "UNDERSTANDING_CHANGED"
    assert client.get(endpoint).json()["decision"] is None

    saved = client.put(endpoint, headers=headers, json={
        "decision": "unsure", "expected_revision": fresh["revision"],
    })
    assert saved.status_code == 200
    assert saved.json()["decision"] == "unsure"


def test_single_generic_word_does_not_force_a_link(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _csrf_b, event_id = _prepare_understanding(
        client,
        second_client,
        "她不重视这次见面。",
        "她可能觉得这次见面不重要。",
        "我那天取消了见面。",
    )
    insight = client.get(
        f"/api/v1/events/{event_id}/understanding"
    ).json()
    assert insight["status"] == "insufficient"
    assert insight["card"] is None
    assert "还不足以关联" in insight["message"]
    assert "取消" not in json.dumps(insight, ensure_ascii=False)

    decision = client.put(
        f"/api/v1/events/{event_id}/understanding",
        json={"decision": "adjust", "note": ""},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert decision.status_code == 400

    draft = client.post(
        f"/api/v1/events/{event_id}/experience-cards/draft",
        json={"source": "understanding"},
        headers={"X-CSRF-Token": csrf_a},
    ).json()
    assert draft["shared_refs"] == []
    assert "我那天取消了见面" not in json.dumps(draft, ensure_ascii=False)


def test_understanding_draft_does_not_store_partner_original(
    client: TestClient, second_client: TestClient
) -> None:
    partner_memory = (
        "那天家里突然有急事，我很慌，只来得及取消，没来得及解释。"
    )
    csrf_a, csrf_b, event_id = _prepare_understanding(
        client,
        second_client,
        "对方遇到了临时困难，来不及解释。",
        "她可能被突发情况耽误，没来得及说明。",
        partner_memory,
    )
    client.put(
        f"/api/v1/events/{event_id}/understanding",
        json={"decision": "adjust", "note": ""},
        headers={"X-CSRF-Token": csrf_a},
    ).raise_for_status()
    before_draft = client.get("/api/v1/experience-cards").json()
    assert before_draft["items"] == []
    draft = client.post(
        f"/api/v1/events/{event_id}/experience-cards/draft",
        json={"source": "understanding"},
        headers={"X-CSRF-Token": csrf_a},
    ).json()
    assert draft["status"] == "draft"
    assert draft["shared_refs"] == ["memory"]
    assert "。。" not in draft["inference"]
    assert partner_memory not in json.dumps(
        {
            key: draft[key]
            for key in (
                "noticed",
                "inference",
                "feeling_expectation",
                "new_info",
                "open_questions",
                "helpful_action",
                "takeaway",
                "next_action",
            )
        },
        ensure_ascii=False,
    )
    assert partner_memory in json.dumps(
        draft["shared_context"], ensure_ascii=False
    )

    db = client.app.state.testing_session()
    try:
        from app.db.models import ExperienceCard

        row = db.get(ExperienceCard, draft["id"])
        assert row is not None
        for key in (
            "noticed",
            "inference",
            "feeling_expectation",
            "new_info",
            "open_questions",
            "helpful_action",
            "takeaway",
            "next_action",
        ):
            assert partner_memory not in getattr(row, key)
        assert '"field": "memory"' in row.shared_refs_json
        assert partner_memory not in row.shared_refs_json
    finally:
        db.close()

    saved = client.post(
        f"/api/v1/experience-cards/{draft['id']}/save",
        json={"allow_long_term": False},
        headers={"X-CSRF-Token": csrf_a},
    ).json()
    assert saved["status"] == "saved"
    assert saved["allow_long_term"] is False
    takeaway = saved["takeaway"]
    assert takeaway

    second_client.delete(
        f"/api/v1/events/{event_id}/sharing",
        headers={"X-CSRF-Token": csrf_b},
    ).raise_for_status()
    read = client.get(
        f"/api/v1/experience-cards/{draft['id']}"
    ).json()
    assert read["takeaway"] == takeaway
    assert read["shared_context"] == []
    assert "我记得的经过" in read["invalid_shared_refs"]
    assert partner_memory not in json.dumps(read, ensure_ascii=False)
    observations = client.get("/api/v1/insights/observations").json()
    assert observations["items"] == []


def test_same_object_in_another_event_is_not_linked(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _csrf_b, event_id = _prepare_understanding(
        client,
        second_client,
        "对方临时取消了会议。",
        "会议可能临时有变化。",
        "我临时取消了会议。",
    )
    insight = client.get(
        f"/api/v1/events/{event_id}/understanding"
    ).json()
    assert insight["status"] == "insufficient"
    assert insight["card"] is None
    assert "会议" not in json.dumps(insight, ensure_ascii=False)
    assert csrf_a


def test_rejoin_does_not_restore_old_share(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id, _token, _title = _pair(
        client, second_client
    )
    partner_memory = "B 明确分享后撤回的虚构内容"
    _own_version(client, csrf_a, event_id, "A 的版本")
    _own_version(second_client, csrf_b, event_id, partner_memory)
    _share(second_client, csrf_b, event_id, share_memory=True)

    together = client.get(
        f"/api/v1/events/{event_id}/together"
    ).json()
    assert together["partner_shared"]["memory"] == partner_memory

    second_client.post(
        f"/api/v1/events/{event_id}/leave",
        headers={"X-CSRF-Token": csrf_b},
    ).raise_for_status()
    new_token = _invite(client, csrf_a, event_id)
    _accept(second_client, csrf_b, new_token)

    together = client.get(
        f"/api/v1/events/{event_id}/together"
    ).json()
    assert together["partner_shared"] is None
    assert together["partner_shared_available"] is False
    diff = client.get(f"/api/v1/events/{event_id}/diff").json()
    assert partner_memory not in json.dumps(diff, ensure_ascii=False)


def test_owner_end_clears_both_shared_snapshots(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, csrf_b, event_id, _token, _title = _pair(
        client, second_client
    )
    partner_memory = "B 结束前分享的虚构内容"
    _own_version(client, csrf_a, event_id, "A 的分享内容")
    _own_version(second_client, csrf_b, event_id, partner_memory)
    _share(client, csrf_a, event_id, share_memory=True)
    _share(second_client, csrf_b, event_id, share_memory=True)

    assert client.get(
        f"/api/v1/events/{event_id}/together"
    ).json()["partner_shared"]["memory"] == partner_memory

    client.post(
        f"/api/v1/events/{event_id}/end-shared",
        headers={"X-CSRF-Token": csrf_a},
    ).raise_for_status()

    after_end = client.get(
        f"/api/v1/events/{event_id}/together"
    ).json()
    assert after_end["partner_shared"] is None
    assert after_end["partner_shared_available"] is False

    new_token = _invite(client, csrf_a, event_id)
    _accept(second_client, csrf_b, new_token)
    rejoin = client.get(
        f"/api/v1/events/{event_id}/together"
    ).json()
    assert rejoin["partner_shared"] is None
    assert rejoin["partner_shared_available"] is False
    assert partner_memory not in json.dumps(
        client.get(f"/api/v1/events/{event_id}/diff").json(),
        ensure_ascii=False,
    )
