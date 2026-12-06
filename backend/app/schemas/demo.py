from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.invites import ParticipantNarrativePayload


DEMO_PARTNER_NAME = "【演示】虚构参与者"
DEMO_PARTNER_EXAMPLE = ParticipantNarrativePayload(
    memory="那天家里突然有急事，需要我临时赶回去。当时压力很大，我只来得及发消息取消见面，没来得及解释。",
    known_info="我知道我们约好了周六下午见面。我当时不知道那条消息会让她担心。",
    feelings="我很着急，也有点抱歉。",
    hope="等事情忙完，我想重新约一个时间。",
)


class DemoPartnerInvite(BaseModel):
    token: str = Field(min_length=1, max_length=128)


class DemoSeedRequest(BaseModel):
    variant: Literal["candidate", "insufficient"] = "candidate"


class DemoSeedRead(BaseModel):
    event_id: str
    variant: Literal["candidate", "insufficient"]
    path: str
    label: str
