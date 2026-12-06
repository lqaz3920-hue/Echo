from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import as_utc
from app.db.models import Narrative
from app.schemas.analysis import NarrativeRead


def get_narrative(db: Session, user_id: str, event_id: str) -> Narrative | None:
    return db.execute(
        select(Narrative).where(
            Narrative.event_id == event_id,
            Narrative.user_id == user_id,
        )
    ).scalar_one_or_none()


def upsert_narrative(
    db: Session, user_id: str, event_id: str, content: str
) -> Narrative:
    narrative = get_narrative(db, user_id, event_id)
    if narrative is None:
        narrative = Narrative(event_id=event_id, user_id=user_id, content=content)
        db.add(narrative)
    else:
        narrative.content = content
        db.add(narrative)
    db.commit()
    db.refresh(narrative)
    return narrative


def to_narrative_read(narrative: Narrative | None) -> NarrativeRead:
    if narrative is None:
        return NarrativeRead(content="", exists=False, updated_at=None)
    return NarrativeRead(
        content=narrative.content,
        exists=True,
        updated_at=as_utc(narrative.updated_at),
    )
