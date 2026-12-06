from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.ai.schemas import ExpressionFeedback


class HypothesisRead(BaseModel):
    id: str
    name: str
    description: str
    why_compatible: str
    missing_info: str
    gentle_question: str
    order_index: int


class HypothesisRunRead(BaseModel):
    id: str
    provider: str
    model: str
    mode: Literal["mock", "real"]
    is_ai_generated: bool
    label: str
    prompt_version: str
    created_at: datetime


class HypothesesRead(BaseModel):
    run: HypothesisRunRead | None = None
    items: list[HypothesisRead] = Field(default_factory=list)
    stale: bool = False
    llm_consent: bool = False
    consent_policy_version: str
    narrative_updated_at: datetime | None = None


class HypothesisRequest(BaseModel):
    consent: bool = False


class ExpressionRequest(BaseModel):
    draft: str = Field(min_length=1, max_length=3000)
    consent: bool = False

    @field_validator("draft")
    @classmethod
    def strip_draft(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("准备说的话不能为空")
        return value


class ExpressionCheckRead(BaseModel):
    id: str
    draft_text: str
    feedback: ExpressionFeedback
    provider: str
    model: str
    mode: Literal["mock", "real"]
    is_ai_generated: bool
    label: str
    prompt_version: str
    created_at: datetime
    stale: bool = False


class ExpressionCheckResponse(BaseModel):
    check: ExpressionCheckRead | None = None
    llm_consent: bool = False
    consent_policy_version: str
