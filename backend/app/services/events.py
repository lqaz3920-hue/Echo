from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import Event
from app.schemas.event import (
    EventCreate,
    EventListItem,
    EventRead,
    EventUpdate,
    SelfCard,
)


def _short(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


def build_self_card(event: Event) -> SelfCard:
    """阶段 2：固定规则模板，不调用模型。"""
    return SelfCard(
        summary=(
            f"你正在回看「{_short(event.title, 40)}」。"
            "这张卡片先把你的目的和感受放在一起，不急着下结论。"
        ),
        prompts=[
            f"你写下的回看目的是：{_short(event.purpose, 180)}",
            f"你此刻的感受是：{_short(event.feeling, 180)}",
            "下一步可以试着区分：哪些是事实，哪些是你的推测。",
        ],
        disclaimer=(
            "这张回望卡由固定规则模板生成，不是 AI 分析，"
            "也不代表对方的想法或任何关系结论。"
        ),
        next_step="现在可以进入单人整理：写下事件经过，生成事实 / 推测 / 期待 / 未知四类结果，并逐条编辑或删除；也可以生成双人邀请，由对方自愿加入。",
    )


def to_event_read(event: Event) -> EventRead:
    return EventRead(
        id=event.id,
        title=event.title,
        purpose=event.purpose,
        feeling=event.feeling,
        relationship_type=event.relationship_type,
        created_at=as_utc(event.created_at),
        updated_at=as_utc(event.updated_at),
        self_card=build_self_card(event),
        demo_case=event.demo_case,
    )


def to_list_item(event: Event) -> EventListItem:
    return EventListItem(
        id=event.id,
        title=event.title,
        relationship_type=event.relationship_type,
        purpose_preview=_short(event.purpose, 72),
        created_at=as_utc(event.created_at),
        updated_at=as_utc(event.updated_at),
    )


def create_event(
    db: Session, owner_id: str, payload: EventCreate, *, demo_case: str | None = None
) -> Event:
    event = Event(owner_id=owner_id, demo_case=demo_case, **payload.model_dump())
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def list_events(db: Session, owner_id: str, limit: int = 50) -> tuple[list[Event], int]:
    base_filter = Event.owner_id == owner_id
    total = db.execute(
        select(func.count()).select_from(Event).where(base_filter)
    ).scalar_one()
    events = list(
        db.execute(
            select(Event)
            .where(base_filter)
            .order_by(Event.updated_at.desc(), Event.created_at.desc())
            .limit(limit)
        ).scalars()
    )
    return events, int(total)


def get_owned_event(db: Session, owner_id: str, event_id: str) -> Event:
    event = db.execute(
        select(Event).where(Event.id == event_id, Event.owner_id == owner_id)
    ).scalar_one_or_none()
    if event is None:
        # 对他人的事件统一返回 404，避免泄露事件是否存在。
        raise AppError(
            "EVENT_NOT_FOUND",
            "事件不存在，或你没有访问权限。",
            status_code=404,
        )
    return event


def update_event(
    db: Session, owner_id: str, event_id: str, payload: EventUpdate
) -> Event:
    event = get_owned_event(db, owner_id, event_id)
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(event, key, value)
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def delete_event(db: Session, owner_id: str, event_id: str) -> None:
    event = get_owned_event(db, owner_id, event_id)
    db.delete(event)
    db.commit()
    # Cards cascade with the event; long-term observations are user-scoped, so
    # they must be recomputed explicitly instead of keeping stale source ids.
    from app.services.experience_cards import recompute_observations

    recompute_observations(db, owner_id)
