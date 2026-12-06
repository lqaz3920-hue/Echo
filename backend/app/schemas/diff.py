from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

DiffFieldKey = Literal["memory", "known_info", "feelings", "hope"]
DiffState = Literal["both", "owner_only", "participant_only", "neither"]


class DiffFieldComparison(BaseModel):
    key: DiffFieldKey
    label: str
    owner_text: str | None = None
    participant_text: str | None = None
    state: DiffState
    exact_same: bool | None = None


class DiffObservation(BaseModel):
    kind: Literal[
        "both_shared",
        "different_wording",
        "one_sided",
        "feeling_difference",
        "insufficient",
    ]
    title: str
    description: str


class DiffRead(BaseModel):
    event_id: str
    event_title: str
    demo_case: str | None = None
    role: Literal["owner", "participant"]
    status: Literal["no_shared", "partial", "ready"]
    generated_by: Literal["rules"] = "rules"
    label: str = "规则对照 · 非 AI 分析"
    disclaimer: str
    fields: list[DiffFieldComparison] = Field(default_factory=list)
    observations: list[DiffObservation] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    owner_shared_at: datetime | None = None
    participant_shared_at: datetime | None = None
    has_own_version: bool = False
    partner_shared_available: bool = False
    partner_content_locked: bool = False
