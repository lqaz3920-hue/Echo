from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

DEFAULT_EVENT = {
    "title": "约好周末见面，对方临时取消",
    "purpose": "想理解自己的失落，也想练习怎么表达。",
    "feeling": "失落、有点生气，也有点不敢再约。",
    "relationship_type": "友情",
}


def start_session(client: TestClient) -> tuple[str, str]:
    response = client.post("/api/v1/session")
    assert response.status_code == 200, response.text
    body = response.json()
    return body["csrf_token"], body["user"]["id"]


def create_event(
    client: TestClient,
    csrf: str,
    **overrides: Any,
) -> dict:
    payload = {**DEFAULT_EVENT, **overrides}
    response = client.post(
        "/api/v1/events",
        json=payload,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 201, response.text
    return response.json()
