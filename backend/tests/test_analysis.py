from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from app.api.routes import analysis as analysis_routes
from app.core.errors import AppError
from tests.helpers import create_event, start_session

NARRATIVE = (
    "周五晚上，对方发消息说临时有事，取消了周六下午的见面。"
    "我猜对方可能不太在意这次见面，但我也不确定。"
    "我希望对方能提前一点说，并且我们可以改约一个具体时间。"
)


def save_narrative(
    client: TestClient, csrf: str, event_id: str, content: str = NARRATIVE
):
    return client.put(
        f"/api/v1/events/{event_id}/narrative",
        json={"content": content},
        headers={"X-CSRF-Token": csrf},
    )


def generate_analysis(
    client: TestClient, csrf: str, event_id: str, consent: bool = True
):
    return client.post(
        f"/api/v1/events/{event_id}/analysis",
        json={"consent": consent},
        headers={"X-CSRF-Token": csrf},
    )


def test_narrative_save_read_and_csrf(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)

    empty = client.get(f"/api/v1/events/{event['id']}/narrative")
    assert empty.status_code == 200
    assert empty.json()["exists"] is False
    assert empty.json()["content"] == ""

    missing_csrf = client.put(
        f"/api/v1/events/{event['id']}/narrative",
        json={"content": NARRATIVE},
    )
    assert missing_csrf.status_code == 403

    saved = save_narrative(client, csrf, event["id"])
    assert saved.status_code == 200
    body = saved.json()
    assert body["exists"] is True
    assert body["content"] == NARRATIVE
    assert body["updated_at"]

    read = client.get(f"/api/v1/events/{event['id']}/narrative")
    assert read.status_code == 200
    assert read.json()["content"] == NARRATIVE

    empty_content = save_narrative(client, csrf, event["id"], "   ")
    assert empty_content.status_code == 422
    assert empty_content.json()["error"]["code"] == "VALIDATION_ERROR"


def test_analysis_requires_narrative_and_consent(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)

    no_narrative = generate_analysis(client, csrf, event["id"])
    assert no_narrative.status_code == 400
    assert no_narrative.json()["error"]["code"] == "NARRATIVE_REQUIRED"

    save_narrative(client, csrf, event["id"])

    no_consent = generate_analysis(client, csrf, event["id"], consent=False)
    assert no_consent.status_code == 400
    assert no_consent.json()["error"]["code"] == "LLM_CONSENT_REQUIRED"

    generated = generate_analysis(client, csrf, event["id"])
    assert generated.status_code == 200, generated.text
    body = generated.json()
    assert body["run"]["mode"] == "mock"
    assert body["run"]["is_ai_generated"] is False
    assert "Mock" in body["run"]["label"]
    assert body["run"]["provider"] == "local-mock"
    assert body["run"]["prompt_version"] == "stage3-v1"
    assert body["llm_consent"] is True
    assert body["stale"] is False
    assert body["consent_policy_version"] == "2026-11-23"
    categories = {item["category"] for item in body["items"]}
    assert categories == {"fact", "inference", "expectation", "unknown"}
    assert all(item["text"] for item in body["items"])

    fetched = client.get(f"/api/v1/events/{event['id']}/analysis")
    assert fetched.status_code == 200
    assert fetched.json()["run"]["id"] == body["run"]["id"]
    assert len(fetched.json()["items"]) == len(body["items"])


def test_analysis_item_edit_delete_and_ownership(
    client: TestClient, second_client: TestClient
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])
    generated = generate_analysis(client, csrf, event["id"]).json()
    item = generated["items"][0]

    edited = client.patch(
        f"/api/v1/analysis-items/{item['id']}",
        json={"text": "这是我编辑后的分类内容。"},
        headers={"X-CSRF-Token": csrf},
    )
    assert edited.status_code == 200
    assert edited.json()["text"] == "这是我编辑后的分类内容。"
    assert edited.json()["user_edited"] is True

    csrf_b, _ = start_session(second_client)
    read_other = second_client.patch(
        f"/api/v1/analysis-items/{item['id']}",
        json={"text": "B 不应修改"},
        headers={"X-CSRF-Token": csrf_b},
    )
    assert read_other.status_code == 404

    delete_other = second_client.delete(
        f"/api/v1/analysis-items/{item['id']}",
        headers={"X-CSRF-Token": csrf_b},
    )
    assert delete_other.status_code == 404

    deleted = client.delete(
        f"/api/v1/analysis-items/{item['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert deleted.status_code == 204

    remaining = client.get(f"/api/v1/events/{event['id']}/analysis").json()
    assert item["id"] not in {entry["id"] for entry in remaining["items"]}


def test_regeneration_replaces_old_results(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])

    first = generate_analysis(client, csrf, event["id"]).json()
    first_run_id = first["run"]["id"]
    first_item_id = first["items"][0]["id"]

    second = generate_analysis(client, csrf, event["id"]).json()
    assert second["run"]["id"] != first_run_id
    assert len(second["items"]) == 4
    assert first_item_id not in {item["id"] for item in second["items"]}

    old_item = client.patch(
        f"/api/v1/analysis-items/{first_item_id}",
        json={"text": "旧结果不应还能修改"},
        headers={"X-CSRF-Token": csrf},
    )
    assert old_item.status_code == 404


def test_narrative_change_marks_analysis_stale(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])
    generated = generate_analysis(client, csrf, event["id"]).json()
    assert generated["stale"] is False

    save_narrative(
        client,
        csrf,
        event["id"],
        NARRATIVE + "后来我又想起一些新的细节。",
    )
    fetched = client.get(f"/api/v1/events/{event['id']}/analysis").json()
    assert fetched["stale"] is True
    assert fetched["run"]["id"] == generated["run"]["id"]


def test_consent_revocation_blocks_regeneration(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])
    generate_analysis(client, csrf, event["id"])

    revoked = client.delete(
        f"/api/v1/events/{event['id']}/llm-consent",
        headers={"X-CSRF-Token": csrf},
    )
    assert revoked.status_code == 204

    fetched = client.get(f"/api/v1/events/{event['id']}/analysis").json()
    assert fetched["llm_consent"] is False

    rejected = generate_analysis(client, csrf, event["id"], consent=False)
    assert rejected.status_code == 400

    accepted = generate_analysis(client, csrf, event["id"], consent=True)
    assert accepted.status_code == 200
    assert accepted.json()["llm_consent"] is True


def test_analysis_requires_session_and_csrf(
    client: TestClient, second_client: TestClient
) -> None:
    assert second_client.get("/api/v1/events/x/analysis").status_code == 401
    assert second_client.post("/api/v1/events/x/analysis", json={"consent": True}).status_code == 401

    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])

    missing_csrf = client.post(
        f"/api/v1/events/{event['id']}/analysis",
        json={"consent": True},
    )
    assert missing_csrf.status_code == 403
    assert missing_csrf.json()["error"]["code"] == "CSRF_INVALID"


def test_cross_session_cannot_read_narrative_or_analysis(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    save_narrative(client, csrf_a, event["id"])
    generate_analysis(client, csrf_a, event["id"])

    start_session(second_client)
    assert (
        second_client.get(f"/api/v1/events/{event['id']}/narrative").status_code
        == 404
    )
    assert (
        second_client.get(f"/api/v1/events/{event['id']}/analysis").status_code
        == 404
    )


def test_deleting_event_cascades_analysis(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])
    generated = generate_analysis(client, csrf, event["id"]).json()
    item_id = generated["items"][0]["id"]

    deleted = client.delete(
        f"/api/v1/events/{event['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/events/{event['id']}/analysis").status_code == 404
    assert (
        client.patch(
            f"/api/v1/analysis-items/{item_id}",
            json={"text": "不应还能修改"},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 404
    )


def test_logs_do_not_contain_narrative_or_analysis_text(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    sensitive = "PRIVATE_NARRATIVE_SENTINEL_12345"
    save_narrative(client, csrf, event["id"], sensitive)
    generated = generate_analysis(client, csrf, event["id"])
    assert generated.status_code == 200

    assert sensitive not in caplog.text
    assert csrf not in caplog.text
    assert "PRIVATE_NARRATIVE" not in caplog.text


class FailingLLM:
    async def extract(self, narrative: str):
        raise AppError(
            "LLM_UPSTREAM_ERROR",
            "模拟模型服务失败，旧结果应保留。",
            status_code=502,
        )


def test_failed_regeneration_preserves_old_results_and_edits(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])

    first = generate_analysis(client, csrf, event["id"]).json()
    first_run_id = first["run"]["id"]
    first_item = first["items"][0]
    edited_text = "我手动编辑过、不能因生成失败而丢失的内容。"
    edited = client.patch(
        f"/api/v1/analysis-items/{first_item['id']}",
        json={"text": edited_text},
        headers={"X-CSRF-Token": csrf},
    )
    assert edited.status_code == 200

    monkeypatch.setattr(
        analysis_routes,
        "get_llm_client",
        lambda settings: FailingLLM(),
    )
    failed = generate_analysis(client, csrf, event["id"])
    assert failed.status_code == 502
    assert failed.json()["error"]["code"] == "LLM_UPSTREAM_ERROR"

    fetched = client.get(f"/api/v1/events/{event['id']}/analysis").json()
    assert fetched["run"]["id"] == first_run_id
    assert len(fetched["items"]) == len(first["items"])
    assert any(item["text"] == edited_text for item in fetched["items"])
    assert any(item["user_edited"] is True for item in fetched["items"])
