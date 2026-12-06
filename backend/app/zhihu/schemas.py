from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ZhihuSearchItem(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    author: str = Field(default="", max_length=120)
    url: str | None = Field(default=None, max_length=1000)
    summary: str = Field(default="", max_length=5000)
    content_type: str = Field(default="", max_length=40)
    vote_up_count: int = Field(default=0, ge=0)
    edit_time: int | None = None
    authority_level: str | None = Field(default=None, max_length=8)


class ZhihuSearchResult(BaseModel):
    items: list[ZhihuSearchItem]
    mode: Literal["mock", "real"]
    provider: str
    label: str
    from_cache: bool = False


class ZhihuScrubRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)


class ZhihuScrubResponse(BaseModel):
    scrubbed_query: str
    changed: bool
    removed: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ZhihuSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    consent: bool = False

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("搜索关键词不能为空")
        return value


class ZhihuSearchRead(BaseModel):
    run_id: str | None = None
    query: str = ""
    items: list[ZhihuSearchItem] = Field(default_factory=list)
    mode: Literal["mock", "real"] = "mock"
    provider: str = ""
    label: str = ""
    result_count: int = 0
    from_cache: bool = False
    searched_at: datetime | None = None
    zhihu_consent: bool = False
    consent_policy_version: str
