from __future__ import annotations

import hashlib

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.schemas import ExtractionResult
from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import AnalysisItem, AnalysisRun, Narrative
from app.schemas.analysis import (
    AnalysisItemRead,
    AnalysisItemUpdate,
    AnalysisRead,
    AnalysisRunRead,
)
from app.services.consents import has_active_llm_consent


def _label_for_run(run: AnalysisRun) -> str:
    if run.mode == "mock":
        return "演示模式 · Mock 生成，非真实模型"
    return f"{run.model} 生成 · 请自行核对"


def get_latest_run(
    db: Session, user_id: str, event_id: str
) -> AnalysisRun | None:
    return db.execute(
        select(AnalysisRun)
        .where(
            AnalysisRun.user_id == user_id,
            AnalysisRun.event_id == event_id,
        )
        .order_by(AnalysisRun.created_at.desc(), AnalysisRun.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def get_run_items(db: Session, run_id: str) -> list[AnalysisItem]:
    return list(
        db.execute(
            select(AnalysisItem)
            .where(AnalysisItem.run_id == run_id)
            .order_by(AnalysisItem.order_index, AnalysisItem.created_at)
        ).scalars()
    )


def build_analysis_read(
    db: Session,
    user_id: str,
    event_id: str,
    narrative: Narrative | None,
    policy_version: str,
) -> AnalysisRead:
    run = get_latest_run(db, user_id, event_id)
    if run is None:
        return AnalysisRead(
            run=None,
            items=[],
            stale=False,
            llm_consent=has_active_llm_consent(
                db, user_id, event_id, policy_version
            ),
            consent_policy_version=policy_version,
            narrative_updated_at=(
                as_utc(narrative.updated_at) if narrative else None
            ),
        )

    items = get_run_items(db, run.id)
    stale = bool(
        narrative is not None
        and run.narrative_hash
        != hashlib.sha256(narrative.content.encode("utf-8")).hexdigest()
    )
    return AnalysisRead(
        run=AnalysisRunRead(
            id=run.id,
            provider=run.provider,
            model=run.model,
            mode=run.mode,
            is_ai_generated=run.is_ai_generated,
            label=_label_for_run(run),
            prompt_version=run.prompt_version,
            created_at=as_utc(run.created_at),
        ),
        items=[to_item_read(item) for item in items],
        stale=stale,
        llm_consent=has_active_llm_consent(
            db, user_id, event_id, policy_version
        ),
        consent_policy_version=policy_version,
        narrative_updated_at=as_utc(narrative.updated_at) if narrative else None,
    )


def save_analysis(
    db: Session,
    user_id: str,
    event_id: str,
    narrative: Narrative,
    result: ExtractionResult,
    policy_version: str,
) -> AnalysisRead:
    try:
        # 重新生成时替换旧结果，避免旧分类与新叙述混在一起。
        db.execute(
            delete(AnalysisRun).where(
                AnalysisRun.user_id == user_id,
                AnalysisRun.event_id == event_id,
            )
        )
        run = AnalysisRun(
            event_id=event_id,
            user_id=user_id,
            narrative_id=narrative.id,
            narrative_hash=hashlib.sha256(
                narrative.content.encode("utf-8")
            ).hexdigest(),
            provider=result.provider,
            model=result.model,
            mode=result.mode,
            is_ai_generated=result.is_ai_generated,
            prompt_version=result.prompt_version,
        )
        db.add(run)
        db.flush()

        for index, item in enumerate(result.items):
            db.add(
                AnalysisItem(
                    run_id=run.id,
                    category=item.category,
                    text=item.text,
                    source_excerpt=item.source_excerpt,
                    order_index=index,
                    user_edited=False,
                )
            )
        db.commit()
        db.refresh(run)
    except Exception:
        db.rollback()
        raise

    return build_analysis_read(
        db,
        user_id,
        event_id,
        narrative,
        policy_version,
    )


def to_item_read(item: AnalysisItem) -> AnalysisItemRead:
    return AnalysisItemRead(
        id=item.id,
        category=item.category,
        text=item.text,
        source_excerpt=item.source_excerpt,
        user_edited=item.user_edited,
        order_index=item.order_index,
    )


def get_owned_item(db: Session, user_id: str, item_id: str) -> AnalysisItem:
    item = db.execute(
        select(AnalysisItem)
        .join(AnalysisRun, AnalysisItem.run_id == AnalysisRun.id)
        .where(
            AnalysisItem.id == item_id,
            AnalysisRun.user_id == user_id,
        )
    ).scalar_one_or_none()
    if item is None:
        raise AppError(
            "ANALYSIS_ITEM_NOT_FOUND",
            "分类条目不存在，或你没有访问权限。",
            status_code=404,
        )
    return item


def update_analysis_item(
    db: Session, user_id: str, item_id: str, payload: AnalysisItemUpdate
) -> AnalysisItem:
    item = get_owned_item(db, user_id, item_id)
    item.text = payload.text
    item.user_edited = True
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_analysis_item(db: Session, user_id: str, item_id: str) -> None:
    item = get_owned_item(db, user_id, item_id)
    db.delete(item)
    db.commit()
