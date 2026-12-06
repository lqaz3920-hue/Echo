"""跨事件提示（长期记忆最小闭环）的行为测试。

覆盖目标：
  1. 未确认的观察不产生提示；
  2. 已确认的观察能追溯到来源经验卡；
  3. 用户可回答“这次不同”，且回答后不再重复提问；
  4. “不要再使用”会关闭该观察，之后任何事件都不再提示；
  5. 删除来源经验卡后提示消失；
  6. 取消长期观察授权后提示消失；
  7. 另一用户完全读不到；
  8. 主题不相关时不强行提示；
  9. 信息不足时给出明确说明而不是空转。
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.helpers import create_event, start_session


def _csrf_client(client: TestClient) -> tuple[str, str]:
    return start_session(client)


def _save_card(
    client: TestClient,
    csrf: str,
    event_id: str,
    *,
    takeaway: str,
    noticed: str = "对方说临时有事取消了见面。",
    allow: bool = True,
) -> str:
    r = client.post(
        f"/api/v1/events/{event_id}/experience-cards/draft",
        json={"source": "analysis"},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 201, r.text
    card_id = r.json()["id"]
    r = client.patch(
        f"/api/v1/experience-cards/{card_id}",
        json={
            "noticed": noticed,
            "inference": "我当时猜对方不在意。",
            "feeling_expectation": "我希望提前被告知。",
            "takeaway": takeaway,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200, r.text
    r = client.post(
        f"/api/v1/experience-cards/{card_id}/save",
        json={"allow_long_term": allow},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200, r.text
    return card_id


def _accept_all_observations(client: TestClient, csrf: str) -> list[dict]:
    r = client.get("/api/v1/insights/observations")
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    for item in items:
        r = client.patch(
            f"/api/v1/insights/observations/{item['id']}",
            json={"status": "accepted"},
            headers={"X-CSRF-Token": csrf},
        )
        assert r.status_code == 200, r.text
    return items


def _seed_two_cards(client: TestClient, csrf: str) -> tuple[str, str]:
    """两件“约定临时变化”的事，生成一个可提示的观察。"""
    e1 = create_event(client, csrf, title="先是约好见面被取消")
    e2 = create_event(client, csrf, title="后来又一次临时改期")
    c1 = _save_card(
        client, csrf, e1["id"], takeaway="临时取消让我担心自己不被重视。"
    )
    c2 = _save_card(
        client, csrf, e2["id"], takeaway="改期没有解释时，我会先往坏处想。"
    )
    return c1, c2


def test_no_prompt_without_confirmed_observation(client: TestClient) -> None:
    csrf, _ = _csrf_client(client)
    _seed_two_cards(client, csrf)

    # 观察存在但仍是 pending，未确认 -> 不提示
    target = create_event(client, csrf, title="新的一次临时取消")
    r = client.get(f"/api/v1/events/{target['id']}/remembered-prompts")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["items"] == []
    assert "确认" in body["note"] or "没有" in body["note"]


def test_confirmed_observation_prompts_with_traceable_source(
    client: TestClient,
) -> None:
    csrf, _ = _csrf_client(client)
    c1, c2 = _seed_two_cards(client, csrf)
    observations = _accept_all_observations(client, csrf)
    assert observations, "应有可确认的观察"

    target = create_event(client, csrf, title="又一次临时取消，想再想想")
    body = client.get(f"/api/v1/events/{target['id']}/remembered-prompts").json()
    assert len(body["items"]) == 1
    prompt = body["items"][0]
    assert prompt["based_on"] == "rules"
    assert "规则提示" in prompt["label"]
    # 来源卡片必须可追溯，且只来自用户自己的卡
    source_ids = {card["id"] for card in prompt["source_cards"]}
    assert source_ids and source_ids.issubset({c1, c2})
    # 措辞是可被否定的问题，不是人格结论
    assert "吗" in prompt["prompt"]
    assert "这次" in prompt["prompt"]


def test_answer_different_does_not_repeat(client: TestClient) -> None:
    csrf, _ = _csrf_client(client)
    _seed_two_cards(client, csrf)
    _accept_all_observations(client, csrf)

    target = create_event(client, csrf, title="临时取消，但这次我想确认一下")
    prompt = client.get(
        f"/api/v1/events/{target['id']}/remembered-prompts"
    ).json()["items"][0]

    r = client.post(
        f"/api/v1/events/{target['id']}/remembered-prompts/{prompt['observation_id']}",
        json={"decision": "different", "note": "这次对方提前说明了原因。"},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200, r.text
    assert r.json()["decision"] == "different"

    # 同一事件不再重复问；即使还有其他主题的观察，也不再追问第二条
    again = client.get(f"/api/v1/events/{target['id']}/remembered-prompts").json()
    assert again["items"] == []
    assert "已经回答过一次" in again["note"]

    answers = client.get(
        f"/api/v1/events/{target['id']}/remembered-prompts/answers"
    ).json()
    assert len(answers) == 1
    assert answers[0]["decision_label"] == "这次不一样"


def test_muted_removes_observation_everywhere(client: TestClient) -> None:
    csrf, _ = _csrf_client(client)
    _seed_two_cards(client, csrf)
    _accept_all_observations(client, csrf)

    first = create_event(client, csrf, title="临时取消，第一次提示")
    prompt = client.get(
        f"/api/v1/events/{first['id']}/remembered-prompts"
    ).json()["items"][0]
    r = client.post(
        f"/api/v1/events/{first['id']}/remembered-prompts/{prompt['observation_id']}",
        json={"decision": "muted"},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200, r.text

    # 观察被关闭，列表里不再出现
    remaining = client.get("/api/v1/insights/observations").json()["items"]
    assert all(item["id"] != prompt["observation_id"] for item in remaining)

    # 另一个事件也不再提示
    second = create_event(client, csrf, title="换一件事，也不该再提这条")
    assert client.get(
        f"/api/v1/events/{second['id']}/remembered-prompts"
    ).json()["items"] == []


def test_deleting_source_cards_removes_prompt(client: TestClient) -> None:
    csrf, _ = _csrf_client(client)
    c1, c2 = _seed_two_cards(client, csrf)
    _accept_all_observations(client, csrf)

    target = create_event(client, csrf, title="临时取消的第三次")
    assert client.get(
        f"/api/v1/events/{target['id']}/remembered-prompts"
    ).json()["items"], "删除前应能提示"

    for card_id in (c1, c2):
        r = client.delete(
            f"/api/v1/experience-cards/{card_id}",
            headers={"X-CSRF-Token": csrf},
        )
        assert r.status_code == 204, r.text

    body = client.get(f"/api/v1/events/{target['id']}/remembered-prompts").json()
    assert body["items"] == []


def test_revoking_long_term_permission_removes_prompt(client: TestClient) -> None:
    csrf, _ = _csrf_client(client)
    c1, c2 = _seed_two_cards(client, csrf)
    _accept_all_observations(client, csrf)

    target = create_event(client, csrf, title="临时取消，想不起来是不是同一类")
    assert client.get(
        f"/api/v1/events/{target['id']}/remembered-prompts"
    ).json()["items"]

    # 撤回其中一张卡的长期观察授权
    r = client.post(
        f"/api/v1/experience-cards/{c1}/save",
        json={"allow_long_term": False},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200, r.text

    body = client.get(f"/api/v1/events/{target['id']}/remembered-prompts").json()
    assert body["items"] == [], "只剩一张卡不足以维持重复观察"

    r = client.post(
        f"/api/v1/experience-cards/{c1}/save",
        json={"allow_long_term": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200, r.text
    # 恢复后会重新计算，可能需要重新确认，这里只要求不报错
    assert client.get(
        f"/api/v1/events/{target['id']}/remembered-prompts"
    ).status_code == 200
    assert c2


def test_other_user_cannot_read_prompts(client: TestClient, second_client: TestClient) -> None:
    csrf, _ = _csrf_client(client)
    _seed_two_cards(client, csrf)
    _accept_all_observations(client, csrf)

    target = create_event(client, csrf, title="属于 A 的事件")
    assert client.get(
        f"/api/v1/events/{target['id']}/remembered-prompts"
    ).status_code == 200

    start_session(second_client)
    r = second_client.get(f"/api/v1/events/{target['id']}/remembered-prompts")
    assert r.status_code in (403, 404)

    r = second_client.get(f"/api/v1/events/{target['id']}/remembered-prompts/answers")
    assert r.status_code in (403, 404)


def test_unrelated_event_does_not_force_prompt(client: TestClient) -> None:
    csrf, _ = _csrf_client(client)
    _seed_two_cards(client, csrf)
    _accept_all_observations(client, csrf)

    # 与“约定临时变化”完全无关的叙述
    target = create_event(client, csrf, title="工作汇报被推迟到下周")
    r = client.put(
        f"/api/v1/events/{target['id']}/narrative",
        json={"content": "这周准备汇报材料，领导说下周再看，我有点疲惫。"},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200, r.text

    body = client.get(f"/api/v1/events/{target['id']}/remembered-prompts").json()
    assert body["items"] == [], "主题不相关时不应强行提示"