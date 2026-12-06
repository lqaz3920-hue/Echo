from __future__ import annotations

import json

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import ZhihuSearchRun
from app.services.consents import has_active_zhihu_consent
from app.zhihu.schemas import ZhihuSearchItem, ZhihuSearchRead, ZhihuSearchResult


def _label_for_mode(mode: str) -> str:
    return (
        "Mock 搜索结果 · 非真实知乎内容"
        if mode == "mock"
        else "知乎官方搜索"
    )


def get_latest_run(
    db: Session, user_id: str, event_id: str
) -> ZhihuSearchRun | None:
    return db.execute(
        select(ZhihuSearchRun)
        .where(
            ZhihuSearchRun.user_id == user_id,
            ZhihuSearchRun.event_id == event_id,
        )
        .order_by(ZhihuSearchRun.created_at.desc(), ZhihuSearchRun.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def build_zhihu_read(
    db: Session, user_id: str, event_id: str, policy_version: str
) -> ZhihuSearchRead:
    settings = get_settings()
    run = get_latest_run(db, user_id, event_id)
    consent = has_active_zhihu_consent(
        db, user_id, event_id, policy_version
    )
    if run is None:
        return ZhihuSearchRead(
            mode=settings.zhihu_mode,
            label=_label_for_mode(settings.zhihu_mode),
            zhihu_consent=consent,
            consent_policy_version=policy_version,
        )

    try:
        raw_items = json.loads(run.results_json)
        items = [ZhihuSearchItem.model_validate(item) for item in raw_items]
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise AppError(
            "ZHIHU_DATA_INVALID",
            "保存的知乎搜索结果无法读取，请重新搜索。",
            status_code=500,
        ) from exc

    return ZhihuSearchRead(
        run_id=run.id,
        query=run.query_scrubbed,
        items=items,
        mode=run.mode,
        provider=run.provider,
        label=_label_for_mode(run.mode),
        result_count=run.result_count,
        from_cache=run.from_cache,
        searched_at=as_utc(run.created_at),
        zhihu_consent=consent,
        consent_policy_version=policy_version,
    )


def save_search(
    db: Session,
    user_id: str,
    event_id: str,
    query: str,
    result: ZhihuSearchResult,
) -> ZhihuSearchRead:
    try:
        run = ZhihuSearchRun(
            event_id=event_id,
            user_id=user_id,
            query_scrubbed=query,
            results_json=json.dumps(
                [item.model_dump() for item in result.items],
                ensure_ascii=False,
            ),
            mode=result.mode,
            provider=result.provider,
            result_count=len(result.items),
            from_cache=result.from_cache,
        )
        db.add(run)
        db.commit()
        db.refresh(run)
    except Exception:
        db.rollback()
        raise

    return build_zhihu_read(
        db,
        user_id,
        event_id,
        get_settings().zhihu_policy_version,
    )
