from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.worlds import HypothesisRead

UnderstandingDecision = Literal["adjust", "unsure", "different", "skip"]
HypothesisDecision = Literal[
    "more_understandable",
    "still_possible",
    "less_fit",
    "insufficient",
    "no_judgment",
]
UnderstandingStatus = Literal[
    "ready",
    "no_hypotheses",
    "no_own_version",
    "no_partner_share",
    "insufficient",
    "stale",
]


class UnderstandingCard(BaseModel):
    hypothesis_id: str
    hypothesis_name: str
    hypothesis_description: str
    partner_field: str
    partner_label: str
    partner_text: str | None = None
    partner_shared_at: datetime | None = None
    matched_terms: list[str] = Field(default_factory=list)
    basis: str


class UnderstandingRead(BaseModel):
    event_id: str
    role: Literal["owner", "participant"]
    status: UnderstandingStatus
    generated_by: Literal["rules"] = "rules"
    label: str = "规则提示 · 非 AI 判断"
    disclaimer: str = (
        "这是基于双方当前授权内容的规则关联，只用于提醒可以重新看看的地方，"
        "不证明某种解释为真，也不判断谁对谁错。"
    )
    card: UnderstandingCard | None = None
    revision: str | None = None
    decision: UnderstandingDecision | None = None
    note: str = ""
    decided_at: datetime | None = None
    stale: bool = False
    has_own_version: bool = False
    partner_shared_available: bool = False
    message: str = ""


class UnderstandingDecisionPayload(BaseModel):
    decision: UnderstandingDecision
    note: str = Field(default="", max_length=1000)
    expected_revision: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str) -> str:
        return value.strip()


class HypothesisReflectionItem(BaseModel):
    hypothesis: HypothesisRead
    partner_match: UnderstandingCard | None = None
    decision: HypothesisDecision | None = None
    note: str = ""
    updated_at: datetime | None = None


class HypothesisReflectionList(BaseModel):
    event_id: str
    generated_by: Literal["rules"] = "rules"
    label: str = "规则提示 · 非 AI 判断"
    disclaimer: str = (
        "这些关联按关键词规则生成，只作为候选核对，不代表对方的真实想法。"
        "你的判断默认只有你自己能看到。"
    )
    status: UnderstandingStatus
    has_own_version: bool = False
    partner_shared_available: bool = False
    items: list[HypothesisReflectionItem] = Field(default_factory=list)
    message: str = ""


class HypothesisReflectionPayload(BaseModel):
    decision: HypothesisDecision
    note: str = Field(default="", max_length=1000)

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str) -> str:
        return value.strip()
