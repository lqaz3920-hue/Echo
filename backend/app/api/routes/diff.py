from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_session
from app.core.security import SessionContext
from app.db.session import get_db
from app.schemas.diff import DiffRead
from app.services.diff import build_diff

router = APIRouter(tags=["diff"])


@router.get("/events/{event_id}/diff", response_model=DiffRead)
def read_diff(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> DiffRead:
    return build_diff(db, context.user.id, event_id)
