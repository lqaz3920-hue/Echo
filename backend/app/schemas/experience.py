from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

CardFieldName = Literal[
    "noticed",
    "inference",
    "feeling_expectation",
    "new_info",
    "open_questions",
    "helpful_action",
    "takeaway",
    "next_action",
]
ReflectionDecision = Literal[
    "update", "uncertain", "not_helpful", "discard", "skip"
]


class SharedContextRead(BaseModel):
    field: str
    label: str
    text: str
    shared_at: datetime | None = None


class ExperienceCardRead(BaseModel):
    id: str
    event_id: str
    event_title: str
    status: Literal["draft", "saved"]
    title: str
    noticed: str = ""
    inference: str = ""
    feeling_expectation: str = ""
    new_info: str = ""
    open_questions: str = ""
    helpful_action: str = ""
    takeaway: str = ""
    next_action: str = ""
    field_sources: dict[str, str] = Field(default_factory=dict)
    shared_refs: list[str] = Field(default_factory=list)
    shared_context: list[SharedContextRead] = Field(default_factory=list)
    invalid_shared_refs: list[str] = Field(default_factory=list)
    shared_reflection_decision: ReflectionDecision | None = None
    shared_reflection_note: str = ""
    allow_long_term: bool = False
    generation_mode: Literal["rules", "manual", "llm"] = "rules"
    is_ai_generated: bool = False
    label: str
    confirmed_at: datetime | None = None
    saved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ExperienceCardUpdate(BaseModel):
    noticed: str | None = Field(default=None, max_length=4000)
    inference: str | None = Field(default=None, max_length=4000)
    feeling_expectation: str | None = Field(default=None, max_length=4000)
    new_info: str | None = Field(default=None, max_length=4000)
    open_questions: str | None = Field(default=None, max_length=4000)
    helpful_action: str | None = Field(default=None, max_length=4000)
    takeaway: str | None = Field(default=None, max_length=4000)
    next_action: str | None = Field(default=None, max_length=4000)
    shared_refs: list[str] | None = Field(default=None, max_length=4)
    shared_reflection_decision: ReflectionDecision | None = None
    shared_reflection_note: str | None = Field(default=None, max_length=4000)

    @field_validator(
        "noticed",
        "inference",
        "feeling_expectation",
        "new_info",
        "open_questions",
        "helpful_action",
        "takeaway",
        "next_action",
        "shared_reflection_note",
    )
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()

    @field_validator("shared_refs")
    @classmethod
    def validate_refs(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        allowed = {"memory", "known_info", "feelings", "hope"}
        invalid = set(value) - allowed
        if invalid:
            raise ValueError("不支持的分享字段")
        return list(dict.fromkeys(value))


class ExperienceCardSave(BaseModel):
    allow_long_term: bool = False


class ExperienceCardDraftRequest(BaseModel):
    source: Literal["analysis", "understanding"] = "analysis"


class ExperienceCardListResponse(BaseModel):
    items: list[ExperienceCardRead] = Field(default_factory=list)


class ObservationSourceCard(BaseModel):
    id: str
    title: str
    event_id: str


class LongTermObservationRead(BaseModel):
    id: str
    theme_key: str
    text: str
    sample_count: int
    status: Literal["pending", "accepted", "watching", "dismissed"]
    generated_by: Literal["rules"] = "rules"
    label: str = "规则版 · 非 AI 观察"
    source_cards: list[ObservationSourceCard] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ObservationListResponse(BaseModel):
    items: list[LongTermObservationRead] = Field(default_factory=list)
    note: str = (
        "这些是按关键词规则生成的待确认观察，不是心理诊断，也不是固定人格画像。"
    )


class ObservationUpdate(BaseModel):
    status: Literal["accepted", "watching", "dismissed"]


class RememberedObservationSource(BaseModel):
    """提示的来源经验卡。只暴露标题与用户自己写的收获，不复制对方原文。"""

    id: str
    title: str
    event_id: str
    takeaway: str = ""


class RememberedPrompt(BaseModel):
    observation_id: str
    theme_label: str
    prompt: str
    source_cards: list[RememberedObservationSource] = Field(default_factory=list)
    based_on: Literal["rules"] = "rules"
    label: str = "规则提示 · 来自你确认过的经验卡"
    caveat: str = ""


class RememberedObservationList(BaseModel):
    items: list[RememberedPrompt] = Field(default_factory=list)
    note: str = ""


class RememberDecisionPayload(BaseModel):
    decision: Literal["similar", "different", "unsure", "muted"]
    note: str = Field(default="", max_length=2000)

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str) -> str:
        return value.strip()


class RememberedObservationRead(BaseModel):
    id: str
    event_id: str
    observation_id: str
    theme_label: str
    decision: Literal["similar", "different", "unsure", "muted"]
    decision_label: str
    note: str = ""
    source_cards: list[RememberedObservationSource] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class FollowUpFeedbackPayload(BaseModel):
    """沟通后反馈。刻意保持最少，且不包含任何“关系是否改善”的判断。"""

    communicated: Literal["yes", "no", "planned"]
    got_new_info: Literal["yes", "no", "unclear"]
    helpfulness: Literal["helpful", "neutral", "not_helpful"]
    feeling_note: str = Field(default="", max_length=2000)

    @field_validator("feeling_note")
    @classmethod
    def strip_feeling_note(cls, value: str) -> str:
        return value.strip()


class FollowUpFeedbackRead(BaseModel):
    id: str
    event_id: str
    communicated: Literal["yes", "no", "planned"]
    communicated_label: str
    got_new_info: Literal["yes", "no", "unclear"]
    got_new_info_label: str
    helpfulness: Literal["helpful", "neutral", "not_helpful"]
    helpfulness_label: str
    feeling_note: str = ""
    created_at: datetime
    updated_at: datetime


class ZhihuReferenceCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    url: str = Field(min_length=1, max_length=1000)


class ZhihuReferenceRead(BaseModel):
    id: str
    event_id: str
    title: str
    author: str
    url: str
    summary: str
    content_type: str
    provider: str
    mode: Literal["real"]
    created_at: datetime


class ZhihuReferenceListResponse(BaseModel):
    items: list[ZhihuReferenceRead] = Field(default_factory=list)
