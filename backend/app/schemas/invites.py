from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class InviteCreate(BaseModel):
    estimated_minutes: int = Field(default=15, ge=5, le=120)
    expires_in_days: int = Field(default=7, ge=1, le=14)


class InviteCreated(BaseModel):
    token: str
    invite_path: str
    status: str
    estimated_minutes: int
    expires_at: datetime


class InviteStatusRead(BaseModel):
    exists: bool = False
    status: str | None = None
    estimated_minutes: int | None = None
    expires_at: datetime | None = None
    accepted_at: datetime | None = None
    declined_at: datetime | None = None
    revoked_at: datetime | None = None
    participant_active: bool = False
    participant_joined_at: datetime | None = None


class InviteTokenRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)

    @field_validator("token")
    @classmethod
    def strip_token(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("邀请链接不完整")
        return value


class InvitePreview(BaseModel):
    status: str
    valid: bool
    event_id: str | None = None
    event_title: str | None = None
    purpose: str | None = None
    estimated_minutes: int | None = None
    expires_at: datetime | None = None
    message: str


class InviteAcceptResponse(BaseModel):
    event_id: str
    status: str
    together_path: str


class ParticipantNarrativePayload(BaseModel):
    memory: str = Field(default="", max_length=3000)
    known_info: str = Field(default="", max_length=3000)
    feelings: str = Field(default="", max_length=3000)
    hope: str = Field(default="", max_length=3000)

    @field_validator("memory", "known_info", "feelings", "hope")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class ParticipantNarrativeRead(BaseModel):
    memory: str = ""
    known_info: str = ""
    feelings: str = ""
    hope: str = ""
    share_memory: bool = False
    share_known_info: bool = False
    share_feelings: bool = False
    share_hope: bool = False
    shared_at: datetime | None = None
    updated_at: datetime | None = None


class SharedNarrative(BaseModel):
    memory: str | None = None
    known_info: str | None = None
    feelings: str | None = None
    hope: str | None = None
    shared_at: datetime


class SharingPayload(BaseModel):
    share_memory: bool = False
    share_known_info: bool = False
    share_feelings: bool = False
    share_hope: bool = False


class TogetherRead(BaseModel):
    event_id: str
    event_title: str
    event_purpose: str
    role: Literal["owner", "participant"]
    estimated_minutes: int = 15
    invite_status: str | None = None
    invite_expires_at: datetime | None = None
    participant_active: bool = False
    participant_left: bool = False
    me: ParticipantNarrativeRead = Field(default_factory=ParticipantNarrativeRead)
    partner_shared: SharedNarrative | None = None
    partner_shared_available: bool = False
    demo_case: str | None = None
    demo_version_example: ParticipantNarrativePayload | None = None
    demo_partner_example: ParticipantNarrativePayload | None = None


class PrefillItem(BaseModel):
    category: Literal["fact", "inference", "expectation", "unknown"]
    label: str
    text: str
    source_excerpt: str | None = None


class SharePrefillHypothesis(BaseModel):
    id: str
    name: str


class SharePrefillRead(BaseModel):
    event_id: str
    exists: bool = False
    narrative_excerpt: str = ""
    event_feeling: str = ""
    items: list[PrefillItem] = Field(default_factory=list)
    hypotheses: list[SharePrefillHypothesis] = Field(default_factory=list)
    note: str = (
        "这些内容仍然只有你自己能看到。挑选或修改后，仍需要在保存版本时"
        "再次确认分享范围，才会产生对方可见的快照。"
    )


class ShareDraftRequest(BaseModel):
    consent: bool = False


class ShareDraftRead(BaseModel):
    memory: str = ""
    known_info: str = ""
    feelings: str = ""
    hope: str = ""
    provider: str
    model: str
    mode: Literal["mock", "real"]
    is_ai_generated: bool
    label: str
    prompt_version: str
    share_draft_consent: bool = False
    consent_policy_version: str
