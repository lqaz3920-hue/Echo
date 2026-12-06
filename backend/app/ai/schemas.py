from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Category = Literal["fact", "inference", "expectation", "unknown"]


class ExtractionItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    category: Category
    text: str = Field(min_length=1, max_length=1000)
    source_excerpt: str | None = Field(default=None, max_length=500)

    @field_validator("text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("text 不能为空")
        return value

    @field_validator("source_excerpt")
    @classmethod
    def strip_excerpt(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ExtractionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    items: list[ExtractionItem] = Field(default_factory=list, max_length=30)


class ExtractionResult(BaseModel):
    items: list[ExtractionItem]
    provider: str
    model: str
    mode: Literal["mock", "real"]
    is_ai_generated: bool
    label: str
    prompt_version: str


class HypothesisGenerationItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=2000)
    why_compatible: str = Field(min_length=1, max_length=1000)
    missing_info: str = Field(min_length=1, max_length=1000)
    gentle_question: str = Field(min_length=1, max_length=500)

    @field_validator(
        "name",
        "description",
        "why_compatible",
        "missing_info",
        "gentle_question",
    )
    @classmethod
    def strip_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("字段不能为空")
        return value


class HypothesisGenerationResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    items: list[HypothesisGenerationItem] = Field(
        default_factory=list, max_length=3
    )


class HypothesisResult(BaseModel):
    items: list[HypothesisGenerationItem]
    provider: str
    model: str
    mode: Literal["mock", "real"]
    is_ai_generated: bool
    label: str
    prompt_version: str


FeedbackTopic = Literal[
    "fact_inference",
    "accusation",
    "feelings_expectations",
    "other_space",
    "hypothesis_risk",
]


class ExpressionPoint(BaseModel):
    model_config = ConfigDict(extra="ignore")

    topic: FeedbackTopic
    quote: str | None = Field(default=None, max_length=300)
    observation: str = Field(min_length=1, max_length=800)
    suggestion: str | None = Field(default=None, max_length=800)
    hypothesis_name: str | None = Field(default=None, max_length=120)

    @field_validator("observation")
    @classmethod
    def strip_observation(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("observation 不能为空")
        return value

    @field_validator("quote", "suggestion", "hypothesis_name")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ExpressionFeedback(BaseModel):
    model_config = ConfigDict(extra="ignore")

    summary: str = Field(min_length=1, max_length=800)
    points: list[ExpressionPoint] = Field(default_factory=list, max_length=12)
    rewrite_suggestion: str | None = Field(default=None, max_length=1500)

    @field_validator("summary")
    @classmethod
    def strip_summary(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("summary 不能为空")
        return value

    @field_validator("rewrite_suggestion")
    @classmethod
    def strip_rewrite(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ExpressionResult(BaseModel):
    feedback: ExpressionFeedback
    provider: str
    model: str
    mode: Literal["mock", "real"]
    is_ai_generated: bool
    label: str
    prompt_version: str


class ShareDraftFields(BaseModel):
    model_config = ConfigDict(extra="ignore")

    memory: str = Field(default="", max_length=3000)
    known_info: str = Field(default="", max_length=3000)
    feelings: str = Field(default="", max_length=3000)
    hope: str = Field(default="", max_length=3000)

    @field_validator("memory", "known_info", "feelings", "hope")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class ShareDraftResult(ShareDraftFields):
    provider: str
    model: str
    mode: Literal["mock", "real"]
    is_ai_generated: bool
    label: str
    prompt_version: str
