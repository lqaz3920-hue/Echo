from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Category = Literal["fact", "inference", "expectation", "unknown"]


class NarrativeUpsert(BaseModel):
    content: str = Field(min_length=1, max_length=5000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("事件经过不能为空")
        return value


class NarrativeRead(BaseModel):
    content: str
    exists: bool
    updated_at: datetime | None


class AnalysisRequest(BaseModel):
    consent: bool = False


class AnalysisItemRead(BaseModel):
    id: str
    category: Category
    text: str
    source_excerpt: str | None
    user_edited: bool
    order_index: int


class AnalysisRunRead(BaseModel):
    id: str
    provider: str
    model: str
    mode: Literal["mock", "real"]
    is_ai_generated: bool
    label: str
    prompt_version: str
    created_at: datetime


class AnalysisRead(BaseModel):
    run: AnalysisRunRead | None = None
    items: list[AnalysisItemRead] = Field(default_factory=list)
    stale: bool = False
    llm_consent: bool = False
    consent_policy_version: str
    narrative_updated_at: datetime | None = None


class AnalysisItemUpdate(BaseModel):
    text: str = Field(min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("分类内容不能为空")
        return value
