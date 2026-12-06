from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import SavedZhihuReference, ZhihuSearchRun
from app.schemas.experience import ZhihuReferenceRead
from app.services.invites import get_member_context


def _to_read(ref: SavedZhihuReference) -> ZhihuReferenceRead:
    return ZhihuReferenceRead(
        id=ref.id,
        event_id=ref.event_id,
        title=ref.title,
        author=ref.author,
        url=ref.url,
        summary=ref.summary,
        content_type=ref.content_type,
        provider=ref.provider,
        mode="real",
        created_at=as_utc(ref.created_at),
    )


def add_reference(
    db: Session,
    user_id: str,
    event_id: str,
    title: str,
    url: str,
) -> ZhihuReferenceRead:
    event, _, _ = get_member_context(db, event_id, user_id)
    run = db.execute(
        select(ZhihuSearchRun)
        .where(
            ZhihuSearchRun.event_id == event.id,
            ZhihuSearchRun.user_id == user_id,
        )
        .order_by(ZhihuSearchRun.created_at.desc(), ZhihuSearchRun.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if run is None:
        raise AppError(
            "ZHIHU_SEARCH_REQUIRED",
            "请先在当前事件中完成一次知乎搜索，再保存引用。",
            status_code=400,
        )
    if run.mode != "real":
        raise AppError(
            "ZHIHU_REFERENCE_REAL_ONLY",
            "只有真实知乎搜索结果可以保存为“其他人的经验视角”；Mock 结果不能作为真实引用。",
            status_code=400,
        )
    try:
        items = json.loads(run.results_json)
    except (json.JSONDecodeError, TypeError) as exc:
        raise AppError(
            "ZHIHU_DATA_INVALID",
            "保存的知乎搜索结果无法读取，请重新搜索。",
            status_code=500,
        ) from exc
    if not isinstance(items, list):
        items = []
    matched = next(
        (
            item
            for item in items
            if isinstance(item, dict)
            and item.get("title") == title
            and item.get("url") == url
        ),
        None,
    )
    if matched is None:
        raise AppError(
            "ZHIHU_REFERENCE_NOT_FOUND",
            "这条结果不在最近一次真实搜索结果中，请刷新后重试。",
            status_code=400,
        )
    existing = db.execute(
        select(SavedZhihuReference).where(
            SavedZhihuReference.event_id == event.id,
            SavedZhihuReference.user_id == user_id,
            SavedZhihuReference.url == url,
        )
    ).scalar_one_or_none()
    if existing is not None:
        return _to_read(existing)
    ref = SavedZhihuReference(
        event_id=event.id,
        user_id=user_id,
        source_run_id=run.id,
        title=str(matched.get("title") or "")[:300],
        author=str(matched.get("author") or "")[:120],
        url=str(matched.get("url") or "")[:1000],
        summary=str(matched.get("summary") or "")[:5000],
        content_type=str(matched.get("content_type") or "")[:40],
        provider=str(matched.get("provider") or run.provider)[:80],
        mode="real",
    )
    db.add(ref)
    db.commit()
    db.refresh(ref)
    return _to_read(ref)


def list_references(
    db: Session, user_id: str, event_id: str
) -> list[ZhihuReferenceRead]:
    get_member_context(db, event_id, user_id)
    refs = list(
        db.execute(
            select(SavedZhihuReference)
            .where(
                SavedZhihuReference.event_id == event_id,
                SavedZhihuReference.user_id == user_id,
            )
            .order_by(SavedZhihuReference.created_at.desc())
        ).scalars()
    )
    return [_to_read(ref) for ref in refs]


def delete_reference(db: Session, user_id: str, ref_id: str) -> None:
    ref = db.execute(
        select(SavedZhihuReference).where(
            SavedZhihuReference.id == ref_id,
            SavedZhihuReference.user_id == user_id,
        )
    ).scalar_one_or_none()
    if ref is None:
        raise AppError(
            "ZHIHU_REFERENCE_NOT_FOUND",
            "知乎引用不存在，或你没有访问权限。",
            status_code=404,
        )
    db.delete(ref)
    db.commit()
