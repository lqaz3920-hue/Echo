from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_session, require_csrf
from app.core.security import SessionContext
from app.db.session import get_db
from app.schemas.event import (
    EventCreate,
    EventListResponse,
    EventRead,
    EventUpdate,
)
from app.services.events import (
    create_event,
    delete_event,
    get_owned_event,
    list_events,
    to_event_read,
    to_list_item,
    update_event,
)

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=EventListResponse)
def list_my_events(
    limit: int = Query(default=50, ge=1, le=100),
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> EventListResponse:
    events, total = list_events(db, context.user.id, limit=limit)
    return EventListResponse(items=[to_list_item(event) for event in events], total=total)


@router.post("", response_model=EventRead, status_code=201)
def create_my_event(
    payload: EventCreate,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> EventRead:
    event = create_event(db, context.user.id, payload)
    return to_event_read(event)


@router.get("/{event_id}", response_model=EventRead)
def get_my_event(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> EventRead:
    event = get_owned_event(db, context.user.id, event_id)
    return to_event_read(event)


@router.patch("/{event_id}", response_model=EventRead)
def update_my_event(
    event_id: str,
    payload: EventUpdate,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> EventRead:
    event = update_event(db, context.user.id, event_id, payload)
    return to_event_read(event)


@router.delete("/{event_id}", status_code=204)
def delete_my_event(
    event_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    delete_event(db, context.user.id, event_id)
    return Response(status_code=204)
