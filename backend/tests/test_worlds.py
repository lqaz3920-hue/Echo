from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from app.ai.mock import MockLLMClient
from app.api.routes import worlds as worlds_route
from tests.helpers import create_event, start_session

NARRATIVE = (
    "周五晚上，对方发消息说临时有事，取消了周六下午的见面。"
    "我猜对方可能不太在意这次见面，但我不确定。"
    "我希望对方能提前说明，并改约一个具体时间。"
)


def save_narrative(client: TestClient, csrf: str, event_id: str) -> None:
    response = client.put(
        f"/api/v1/events/{event_id}/narrative",
        json={"content": NARRATIVE},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text


def generate_hypotheses(
    client: TestClient, csrf: str, event_id: str, consent: bool = True
):
    return client.post(
        f"/api/v1/events/{event_id}/hypotheses",
        json={"consent": consent},
        headers={"X-CSRF-Token": csrf},
    )


def check_expression(
    client: TestClient,
    csrf: str,
    event_id: str,
    draft: str = "你总是不在意我。",
    consent: bool = True,
):
    return client.post(
        f"/api/v1/events/{event_id}/expression-check",
        json={"draft": draft, "consent": consent},
        headers={"X-CSRF-Token": csrf},
    )


def test_hypotheses_require_narrative_and_consent(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)

    no_narrative = generate_hypotheses(client, csrf, event["id"])
    assert no_narrative.status_code == 400
    assert no_narrative.json()["error"]["code"] == "NARRATIVE_REQUIRED"

    save_narrative(client, csrf, event["id"])
    no_consent = generate_hypotheses(client, csrf, event["id"], consent=False)
    assert no_consent.status_code == 400
    assert no_consent.json()["error"]["code"] == "LLM_CONSENT_REQUIRED"

    generated = generate_hypotheses(client, csrf, event["id"])
    assert generated.status_code == 200, generated.text
    body = generated.json()
    assert body["run"]["mode"] == "mock"
    assert body["run"]["is_ai_generated"] is False
    assert "Mock" in body["run"]["label"]
    assert 1 <= len(body["items"]) <= 3
    for item in body["items"]:
        assert item["name"]
        assert item["description"]
        assert item["why_compatible"]
        assert item["missing_info"]
        assert item["gentle_question"]
        assert "probability" not in item
        assert "score" not in item
    assert body["llm_consent"] is True
    assert body["stale"] is False

    fetched = client.get(f"/api/v1/events/{event['id']}/hypotheses")
    assert fetched.status_code == 200
    assert fetched.json()["run"]["id"] == body["run"]["id"]


def test_hypotheses_regeneration_and_stale(client: TestClient) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])

    first = generate_hypotheses(client, csrf, event["id"]).json()
    second = generate_hypotheses(client, csrf, event["id"]).json()
    assert first["run"]["id"] != second["run"]["id"]
    assert len(second["items"]) <= 3

    changed = client.put(
        f"/api/v1/events/{event['id']}/narrative",
        json={"content": NARRATIVE + "后来我又想起一个细节。"},
        headers={"X-CSRF-Token": csrf},
    )
    assert changed.status_code == 200
    fetched = client.get(f"/api/v1/events/{event['id']}/hypotheses").json()
    assert fetched["stale"] is True


def test_hypotheses_are_isolated_between_sessions(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    save_narrative(client, csrf_a, event["id"])
    generate_hypotheses(client, csrf_a, event["id"])

    start_session(second_client)
    assert (
        second_client.get(f"/api/v1/events/{event['id']}/hypotheses").status_code
        == 404
    )
    rejected = second_client.post(
        f"/api/v1/events/{event['id']}/hypotheses",
        json={"consent": True},
    )
    assert rejected.status_code == 401 or rejected.status_code == 403


def test_expression_check_requires_narrative_and_consent(
    client: TestClient,
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)

    no_narrative = check_expression(client, csrf, event["id"])
    assert no_narrative.status_code == 400
    assert no_narrative.json()["error"]["code"] == "NARRATIVE_REQUIRED"

    save_narrative(client, csrf, event["id"])
    no_consent = check_expression(client, csrf, event["id"], consent=False)
    assert no_consent.status_code == 400
    assert no_consent.json()["error"]["code"] == "LLM_CONSENT_REQUIRED"

    generated = check_expression(client, csrf, event["id"])
    assert generated.status_code == 200, generated.text
    body = generated.json()
    check = body["check"]
    assert check["mode"] == "mock"
    assert check["is_ai_generated"] is False
    assert "Mock" in check["label"]
    assert check["draft_text"]
    assert check["feedback"]["summary"]
    assert check["feedback"]["points"]
    topics = {point["topic"] for point in check["feedback"]["points"]}
    assert "accusation" in topics
    assert "other_space" in topics


def test_expression_check_uses_hypotheses_and_marks_stale(
    client: TestClient,
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])
    hypotheses = generate_hypotheses(client, csrf, event["id"]).json()

    generated = check_expression(client, csrf, event["id"]).json()
    points = generated["check"]["feedback"]["points"]
    risk_points = [p for p in points if p["topic"] == "hypothesis_risk"]
    assert len(risk_points) == len(hypotheses["items"])

    generate_hypotheses(client, csrf, event["id"])
    fetched = client.get(
        f"/api/v1/events/{event['id']}/expression-check"
    ).json()
    assert fetched["check"]["stale"] is True


def test_expression_check_is_isolated_and_csrf_protected(
    client: TestClient, second_client: TestClient
) -> None:
    csrf_a, _ = start_session(client)
    event = create_event(client, csrf_a)
    save_narrative(client, csrf_a, event["id"])

    missing_csrf = client.post(
        f"/api/v1/events/{event['id']}/expression-check",
        json={"draft": "你总是这样。", "consent": True},
    )
    assert missing_csrf.status_code == 403

    start_session(second_client)
    assert (
        second_client.get(
            f"/api/v1/events/{event['id']}/expression-check"
        ).status_code
        == 404
    )


def test_worlds_logs_do_not_contain_narrative_or_draft(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    sensitive = "PRIVATE_WORLDS_SENTINEL_98765"
    client.put(
        f"/api/v1/events/{event['id']}/narrative",
        json={"content": sensitive},
        headers={"X-CSRF-Token": csrf},
    )
    generate_hypotheses(client, csrf, event["id"])
    check_expression(client, csrf, event["id"], draft=sensitive)
    assert sensitive not in caplog.text
    assert csrf not in caplog.text


class _CapturingMock(MockLLMClient):
    def __init__(self) -> None:
        self.hypothesis_contexts: list[str | None] = []
        self.expression_contexts: list[str | None] = []

    async def generate_hypotheses(
        self, narrative: str, analysis_context: str | None = None
    ):
        self.hypothesis_contexts.append(analysis_context)
        return await super().generate_hypotheses(narrative, analysis_context)

    async def check_expression(
        self,
        narrative: str,
        draft: str,
        hypotheses: list[str],
        analysis_context: str | None = None,
    ):
        self.expression_contexts.append(analysis_context)
        return await super().check_expression(
            narrative, draft, hypotheses, analysis_context
        )


def test_edited_analysis_enters_later_generation_and_invalidates_old_results(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])

    fake = _CapturingMock()
    monkeypatch.setattr(
        worlds_route, "get_llm_client", lambda _settings: fake
    )

    analysis = client.post(
        f"/api/v1/events/{event['id']}/analysis",
        json={"consent": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert analysis.status_code == 200, analysis.text
    items = analysis.json()["items"]
    assert items
    edited_item = next(item for item in items if item["category"] == "fact")
    deleted_item = next(item for item in items if item["id"] != edited_item["id"])
    edited_text = "用户编辑后的事实：周五晚上对方取消了见面。"
    response = client.patch(
        f"/api/v1/analysis-items/{edited_item['id']}",
        json={"text": edited_text},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200
    deleted = client.delete(
        f"/api/v1/analysis-items/{deleted_item['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert deleted.status_code == 204

    hypotheses = generate_hypotheses(client, csrf, event["id"])
    assert hypotheses.status_code == 200, hypotheses.text
    assert fake.hypothesis_contexts
    hypothesis_context = fake.hypothesis_contexts[-1]
    assert hypothesis_context is not None
    assert "用户所述的事实" in hypothesis_context
    assert edited_text in hypothesis_context
    assert deleted_item["text"] not in hypothesis_context

    expression = check_expression(client, csrf, event["id"])
    assert expression.status_code == 200, expression.text
    assert fake.expression_contexts
    assert fake.expression_contexts[-1] == hypothesis_context

    second_edit = client.patch(
        f"/api/v1/analysis-items/{edited_item['id']}",
        json={"text": edited_text + "我又补充了一点。"},
        headers={"X-CSRF-Token": csrf},
    )
    assert second_edit.status_code == 200

    stale_hypotheses = client.get(
        f"/api/v1/events/{event['id']}/hypotheses"
    ).json()
    stale_expression = client.get(
        f"/api/v1/events/{event['id']}/expression-check"
    ).json()
    assert stale_hypotheses["stale"] is True
    assert stale_expression["check"]["stale"] is True


def test_no_analysis_context_still_supports_generation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    csrf, _ = start_session(client)
    event = create_event(client, csrf)
    save_narrative(client, csrf, event["id"])

    fake = _CapturingMock()
    monkeypatch.setattr(
        worlds_route, "get_llm_client", lambda _settings: fake
    )
    response = generate_hypotheses(client, csrf, event["id"])
    assert response.status_code == 200
    assert fake.hypothesis_contexts == [None]
    assert response.json()["stale"] is False
