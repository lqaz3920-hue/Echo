from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_session, require_csrf
from app.core.security import SessionContext
from app.db.session import get_db
from app.schemas.understanding import (
    HypothesisReflectionItem,
    HypothesisReflectionList,
    HypothesisReflectionPayload,
    UnderstandingDecisionPayload,
    UnderstandingRead,
)
from app.services.understanding import (
    build_understanding,
    delete_hypothesis_reflection,
    delete_understanding_decision,
    list_hypothesis_reflections,
    save_hypothesis_reflection,
    save_understanding_decision,
)

router = APIRouter(tags=["understanding"])


@router.get(
    "/events/{event_id}/understanding", response_model=UnderstandingRead
)
def read_understanding(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> UnderstandingRead:
    return build_understanding(db, context.user.id, event_id)


@router.put(
    "/events/{event_id}/understanding", response_model=UnderstandingRead
)
def write_understanding(
    event_id: str,
    payload: UnderstandingDecisionPayload,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> UnderstandingRead:
    return save_understanding_decision(
        db, context.user.id, event_id, payload
    )


@router.delete("/events/{event_id}/understanding", status_code=204)
def remove_understanding(
    event_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    delete_understanding_decision(db, context.user.id, event_id)
    return Response(status_code=204)


@router.get(
    "/events/{event_id}/hypothesis-reflections",
    response_model=HypothesisReflectionList,
)
def read_hypothesis_reflections(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> HypothesisReflectionList:
    return list_hypothesis_reflections(db, context.user.id, event_id)


@router.put(
    "/events/{event_id}/hypothesis-reflections/{hypothesis_id}",
    response_model=HypothesisReflectionItem,
)
def write_hypothesis_reflection(
    event_id: str,
    hypothesis_id: str,
    payload: HypothesisReflectionPayload,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> HypothesisReflectionItem:
    return save_hypothesis_reflection(
        db, context.user.id, event_id, hypothesis_id, payload
    )


@router.delete(
    "/events/{event_id}/hypothesis-reflections/{hypothesis_id}",
    status_code=204,
)
def remove_hypothesis_reflection(
    event_id: str,
    hypothesis_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    delete_hypothesis_reflection(
        db, context.user.id, event_id, hypothesis_id
    )
    return Response(status_code=204)
