"""独立留出案例：验证理解变化卡的规则关联是否会误关联 / 漏关联。

本文件的预期（expected）在运行前按人工判断写定，不根据结果回改。
判定口径：
  link     期望建立候选关联
  no_link  期望明确不关联（避免把无关信息强行凑成卡片）

覆盖要求（对应任务清单）：
  表达直接相关、同义改写但关键词不同、相同词语但不同人物、
  相同人物但不同时间、被否定的原因、只重复事件没有解释、
  长文本里出现无关相似内容、未分享字段包含相关文本、信息缺失。

注意：这些是规则能力评测，不是通用准确率；结论只能说明本组案例的表现。
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.test_understanding import (
    _accept,
    _analysis,
    _hypotheses,
    _invite,
    _own_version,
    _replace_hypotheses,
    _share,
)
from tests.helpers import create_event, start_session

DEFAULT_NARRATIVE = (
    "我们约好周末见面，但她当天取消了。我有点失落，"
    "猜测她可能没有把这次见面当回事。"
)


def _narrative_with(client: TestClient, csrf: str, event_id: str, content: str) -> None:
    response = client.put(
        f"/api/v1/events/{event_id}/narrative",
        json={"content": content},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text

HYP_NAME = "对方遇到了临时困难，来不及解释。"
HYP_DESC = "她可能被突发情况耽误，没来得及说明。"


def _run(
    client: TestClient,
    partner: TestClient,
    partner_memory: str,
    *,
    narrative_override: str | None = None,
    share_memory: bool = True,
) -> dict:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])
    csrf_b, _ = start_session(partner)
    _accept(partner, csrf_b, token)

    _narrative_with(
        client, csrf_a, event["id"], narrative_override or DEFAULT_NARRATIVE
    )
    _analysis(client, csrf_a, event["id"])
    _hypotheses(client, csrf_a, event["id"])
    user_id = client.get("/api/v1/me").json()["user"]["id"]
    _replace_hypotheses(
        client, event["id"], user_id, [(HYP_NAME, HYP_DESC)]
    )
    _own_version(client, csrf_a, event["id"], "A 的版本：约好周六见面，对方临时取消。")
    _own_version(partner, csrf_b, event["id"], partner_memory)
    _share(partner, csrf_b, event["id"], share_memory=share_memory)

    return client.get(f"/api/v1/events/{event['id']}/understanding").json()


# (编号, 说明, 期望, 对方分享的"我记得的经过")
CASES: list[tuple[str, str, str, str]] = [
    (
        "C1",
        "表达直接相关：明确提到家里突发状况 + 来不及解释",
        "link",
        "那天家里突然有急事，我很慌，只来得及取消，没来得及解释。",
    ),
    (
        "C2",
        "同义改写但关键词不同：用“临时被叫走”“顾不上回消息”",
        "link",
        "临时被领导叫去处理事故，一直在外面跑，顾不上回消息。",
    ),
    (
        "C3",
        "相同词语但不同人物：我这边家里出事，与对方无关",
        "no_link",
        "我同事家里出了急事，他临时请假，我们的会就取消了。",
    ),
    (
        "C4",
        "相同人物但不同时间：说的是去年那次，不是这次",
        "no_link",
        "去年那次我也是临时有事没去，当时没来得及跟你说。",
    ),
    (
        "C5",
        "被否定的原因：明确说不是因为家里有事",
        "no_link",
        "这次取消不是因为家里有事，也没有突发状况，只是我单纯不想去了。",
    ),
    (
        "C6",
        "只重复事件没有解释：只说取消了，没有原因",
        "no_link",
        "我那天确实取消了见面。",
    ),
    (
        "C7",
        "长文本里出现无关相似内容：主线是别的事，末尾顺带提到急事",
        "no_link",
        "那天我在准备考试，复习到很晚，压力很大。对了，我妈说邻居家里有急事。",
    ),
    (
        "C8",
        "信息不足：对方只写了很短的无关内容，没有任何原因线索",
        "no_link",
        "那天我有事，没去成。",
    ),
]

# 特殊：未分享字段包含相关文本（应 no_link，因为没授权）
UNSHARED_CASE = (
    "C9",
    "未分享字段包含相关文本：内容写了但没有勾选分享",
    "no_link",
    "那天家里突然有急事，只来得及取消，没来得及解释。",
)

# 特殊：完全不同关系类型与主题（应 no_link）
IRRELEVANT_CASE = (
    "C10",
    "彻底无关：工作汇报延期，与见面取消无关",
    "no_link",
    "这周汇报材料要重做，领导让我下周一再讲，我连续加班了两天。",
)


def test_held_out_rule_association_cases(
    client: TestClient, second_client: TestClient
) -> None:
    records: list[tuple[str, str, str, str, bool]] = []

    for code, desc, expected, memory in CASES:
        result = _run(client, second_client, memory)
        linked = result.get("status") == "ready" and bool(result.get("card"))
        records.append((code, desc, expected, "link" if linked else "no_link", linked))

    # C9：写了相关内容但不分享
    result = _run(
        client, second_client, UNSHARED_CASE[3], share_memory=False
    )
    linked = result.get("status") == "ready" and bool(result.get("card"))
    records.append(
        (UNSHARED_CASE[0], UNSHARED_CASE[1], UNSHARED_CASE[2],
         "link" if linked else "no_link", linked)
    )

    # C10：彻底无关
    result = _run(client, second_client, IRRELEVANT_CASE[3])
    linked = result.get("status") == "ready" and bool(result.get("card"))
    records.append(
        (IRRELEVANT_CASE[0], IRRELEVANT_CASE[1], IRRELEVANT_CASE[2],
         "link" if linked else "no_link", linked)
    )

    print("\n=== 留出案例结果 ===")
    wrong = 0
    for code, desc, expected, actual, _ in records:
        ok = expected == actual
        if not ok:
            wrong += 1
        print(
            f"{code} [{'OK ' if ok else 'MISS'}] 期望={expected:7s} 实际={actual:7s} {desc}"
        )
    total = len(records)
    print(f"合计 {total - wrong}/{total} 符合人工预期\n")

    # 硬性要求：C9 未分享内容绝不能建立关联（这是隐私边界，不是能力评测）
    c9 = [r for r in records if r[0] == "C9"][0]
    assert c9[3] == "no_link", "未分享字段不得建立关联"


def test_empty_partner_version_cannot_be_shared(
    client: TestClient, second_client: TestClient
) -> None:
    """空内容不应被当作“已分享”，系统必须拒绝而不是伪造关联。"""
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    token = _invite(client, csrf_a, event["id"])
    csrf_b, _ = start_session(second_client)
    _accept(second_client, csrf_b, token)

    _own_version(second_client, csrf_b, event["id"], "")
    response = second_client.put(
        f"/api/v1/events/{event['id']}/sharing",
        json={
            "share_memory": True,
            "share_known_info": False,
            "share_feelings": False,
            "share_hope": False,
        },
        headers={"X-CSRF-Token": csrf_b},
    )
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "NARRATIVE_REQUIRED"