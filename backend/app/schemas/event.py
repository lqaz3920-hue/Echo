from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class SelfCard(BaseModel):
    """阶段 2 的即时回望卡。

    这是固定规则模板，不是模型分析。字段显式暴露来源，避免被误解为 AI。
    """

    source: Literal["rules"] = "rules"
    is_ai_generated: bool = False
    label: str = "规则生成 · 非 AI 分析"
    summary: str
    prompts: list[str]
    disclaimer: str
    next_step: str


class EventBase(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    purpose: str = Field(min_length=1, max_length=2000)
    feeling: str = Field(min_length=1, max_length=2000)
    relationship_type: str | None = Field(default=None, max_length=40)

    @field_validator("title", "purpose", "feeling")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value

    @field_validator("relationship_type")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class EventCreate(EventBase):
    pass


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    purpose: str | None = Field(default=None, min_length=1, max_length=2000)
    feeling: str | None = Field(default=None, min_length=1, max_length=2000)
    relationship_type: str | None = Field(default=None, max_length=40)

    @field_validator("title", "purpose", "feeling")
    @classmethod
    def strip_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value

    @field_validator("relationship_type")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def validate_patch(self) -> "EventUpdate":
        if not self.model_fields_set:
            raise ValueError("至少提供一个要修改的字段")
        for field_name in ("title", "purpose", "feeling"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} 不能设为空值")
        return self


class EventRead(BaseModel):
    id: str
    title: str
    purpose: str
    feeling: str
    relationship_type: str | None
    created_at: datetime
    updated_at: datetime
    self_card: SelfCard
    demo_case: str | None = None


class EventListItem(BaseModel):
    id: str
    title: str
    relationship_type: str | None
    purpose_preview: str
    created_at: datetime
    updated_at: datetime


class EventListResponse(BaseModel):
    items: list[EventListItem]
    total: int
