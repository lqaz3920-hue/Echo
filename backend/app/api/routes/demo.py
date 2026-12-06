from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_csrf
from app.core.security import SessionContext
from app.db.models import Event
from app.db.session import get_db
from app.schemas.demo import DemoSeedRead, DemoSeedRequest
from app.schemas.demo import DemoPartnerInvite
from app.schemas.event import EventCreate, EventRead
from app.schemas.invites import InviteAcceptResponse, SharingPayload, TogetherRead
from app.services.demo import (
    join_as_demo_partner,
    require_demo_mode,
    seed_demo_event,
    share_as_demo_partner,
)
from app.services.events import create_event, to_event_read
from app.services.invites import get_together

router = APIRouter(tags=["demo"])


@router.post("/demo/seed", response_model=DemoSeedRead, status_code=201)
def create_demo(
    payload: DemoSeedRequest,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> DemoSeedRead:
    return seed_demo_event(db, context.user.id, payload.variant)


@router.post("/demo/events", response_model=EventRead, status_code=201)
def create_guided_demo(
    payload: EventCreate,
    case: Literal["guided", "follow_up"] = "guided",
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> EventRead:
    require_demo_mode()
    owner_id = context.user.id
    if case == "follow_up":
        existing = db.scalars(
            select(Event)
            .where(Event.owner_id == owner_id, Event.demo_case == "follow_up")
            .order_by(Event.created_at)
            .limit(1)
        ).first()
        if existing is not None:
            return to_event_read(existing)
    return to_event_read(create_event(db, owner_id, payload, demo_case=case))


@router.post("/demo/events/{event_id}/partner", response_model=InviteAcceptResponse)
def accept_as_demo_partner(
    event_id: str,
    payload: DemoPartnerInvite,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> InviteAcceptResponse:
    return join_as_demo_partner(db, context.user.id, event_id, payload.token)


@router.put("/demo/events/{event_id}/partner/sharing", response_model=TogetherRead)
def confirm_demo_partner_sharing(
    event_id: str,
    payload: SharingPayload,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> TogetherRead:
    share_as_demo_partner(db, context.user.id, event_id, payload)
    return get_together(db, context.user.id, event_id)
