"""沟通后反馈：轻量、可跳过、不生成“改善结论”。

明确不做的事：
  - 不判断关系是否变好；
  - 不把“没有和好”记为失败；
  - 不根据一次反馈生成人格结论；
  - 不向对方或任何人展示。
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import Event, FollowUpFeedback, utcnow
from app.schemas.experience import (
    FollowUpFeedbackPayload,
    FollowUpFeedbackRead,
)

_LABELS = {
    "communicated": {
        "yes": "已经聊过了",
        "no": "还没有聊",
        "planned": "打算找时间聊",
    },
    "got_new_info": {
        "yes": "知道了新信息",
        "no": "没有新信息",
        "unclear": "还不太确定",
    },
    "helpfulness": {
        "helpful": "对这次有帮助",
        "neutral": "说不上来",
        "not_helpful": "这次没帮上",
    },
}


def _event(db: Session, user_id: str, event_id: str) -> Event:
    event = db.get(Event, event_id)
    if event is None or event.owner_id != user_id:
        raise AppError(
            "EVENT_NOT_FOUND", "事件不存在，或你没有访问权限。", status_code=404
        )
    return event


def _to_read(record: FollowUpFeedback) -> FollowUpFeedbackRead:
    return FollowUpFeedbackRead(
        id=record.id,
        event_id=record.event_id,
        communicated=record.communicated,
        communicated_label=_LABELS["communicated"][record.communicated],
        got_new_info=record.got_new_info,
        got_new_info_label=_LABELS["got_new_info"][record.got_new_info],
        helpfulness=record.helpfulness,
        helpfulness_label=_LABELS["helpfulness"][record.helpfulness],
        feeling_note=record.feeling_note,
        created_at=as_utc(record.created_at),
        updated_at=as_utc(record.updated_at),
    )


def get_feedback(
    db: Session, user_id: str, event_id: str
) -> FollowUpFeedbackRead | None:
    _event(db, user_id, event_id)
    record = db.execute(
        select(FollowUpFeedback).where(
            FollowUpFeedback.user_id == user_id,
            FollowUpFeedback.event_id == event_id,
        )
    ).scalar_one_or_none()
    return _to_read(record) if record else None


def upsert_feedback(
    db: Session, user_id: str, event_id: str, payload: FollowUpFeedbackPayload
) -> FollowUpFeedbackRead:
    _event(db, user_id, event_id)
    record = db.execute(
        select(FollowUpFeedback).where(
            FollowUpFeedback.user_id == user_id,
            FollowUpFeedback.event_id == event_id,
        )
    ).scalar_one_or_none()
    note = (payload.feeling_note or "").strip()[:2000]
    if record is None:
        record = FollowUpFeedback(
            user_id=user_id,
            event_id=event_id,
            communicated=payload.communicated,
            got_new_info=payload.got_new_info,
            helpfulness=payload.helpfulness,
            feeling_note=note,
        )
    else:
        record.communicated = payload.communicated
        record.got_new_info = payload.got_new_info
        record.helpfulness = payload.helpfulness
        record.feeling_note = note
        record.updated_at = utcnow()
    db.add(record)
    db.commit()
    db.refresh(record)
    return _to_read(record)


def delete_feedback(db: Session, user_id: str, event_id: str) -> None:
    _event(db, user_id, event_id)
    db.execute(
        delete(FollowUpFeedback).where(
            FollowUpFeedback.user_id == user_id,
            FollowUpFeedback.event_id == event_id,
        )
    )
    db.commit()