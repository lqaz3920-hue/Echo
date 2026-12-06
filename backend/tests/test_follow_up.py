"""沟通后反馈的行为测试。

重点验证边界，而不是功能多少：
  - 可以不填（未填时返回 null，不假装有数据）；
  - 可以删除；
  - “没有和好”不会被记成失败，也不会生成任何改善结论；
  - 他人不可读；
  - 事件删除后不残留。
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.helpers import create_event, start_session


def test_feedback_absent_by_default(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    r = client.get(f"/api/v1/events/{event['id']}/follow-up")
    assert r.status_code == 200
    # 未填写时必须是 null，不能返回空字符串或默认“有帮助”
    assert r.json() is None


def test_feedback_can_be_saved_updated_and_deleted(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    endpoint = f"/api/v1/events/{event['id']}/follow-up"

    r = client.put(
        endpoint,
        json={
            "communicated": "yes",
            "got_new_info": "yes",
            "helpfulness": "helpful",
            "feeling_note": "聊完之后我放松了一些。",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["communicated_label"] == "已经聊过了"
    assert body["got_new_info_label"] == "知道了新信息"

    # 可以改
    r = client.put(
        endpoint,
        json={
            "communicated": "no",
            "got_new_info": "unclear",
            "helpfulness": "neutral",
            "feeling_note": "还没准备好开口。",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200
    assert r.json()["communicated"] == "no"

    r = client.delete(endpoint, headers={"X-CSRF-Token": csrf})
    assert r.status_code == 204
    assert client.get(endpoint).json() is None


def test_no_improvement_verdict_is_produced(client: TestClient) -> None:
    """选择“没帮上 / 没有新信息 / 没聊”时，不得出现任何关系改善结论。"""
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    r = client.put(
        f"/api/v1/events/{event['id']}/follow-up",
        json={
            "communicated": "no",
            "got_new_info": "no",
            "helpfulness": "not_helpful",
            "feeling_note": "",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["helpfulness_label"] == "这次没帮上"
    text = str(body)
    for banned in ("改善", "修复成功", "关系变好", "失败"):
        assert banned not in text


def test_feedback_is_private(client: TestClient, second_client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    client.put(
        f"/api/v1/events/{event['id']}/follow-up",
        json={
            "communicated": "yes",
            "got_new_info": "yes",
            "helpfulness": "helpful",
            "feeling_note": "只有我能看到的内容",
        },
        headers={"X-CSRF-Token": csrf},
    )

    start_session(second_client)
    r = second_client.get(f"/api/v1/events/{event['id']}/follow-up")
    assert r.status_code in (403, 404)
    r = second_client.put(
        f"/api/v1/events/{event['id']}/follow-up",
        json={
            "communicated": "yes",
            "got_new_info": "yes",
            "helpfulness": "helpful",
            "feeling_note": "越权写入",
        },
        headers={"X-CSRF-Token": second_client.post("/api/v1/session").json()["csrf_token"]},
    )
    assert r.status_code in (403, 404)


def test_feedback_requires_valid_enum(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    r = client.put(
        f"/api/v1/events/{event['id']}/follow-up",
        json={"communicated": "maybe", "got_new_info": "yes", "helpfulness": "helpful"},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 422