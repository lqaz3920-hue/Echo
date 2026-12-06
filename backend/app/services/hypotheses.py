from __future__ import annotations

import hashlib

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.schemas import HypothesisResult
from app.core.time import as_utc
from app.db.models import (
    Hypothesis,
    HypothesisReflection,
    HypothesisRun,
    Narrative,
    UnderstandingReflection,
)
from app.schemas.worlds import HypothesisRead, HypothesisRunRead, HypothesesRead
from app.services.analysis_context import AnalysisContext
from app.services.consents import has_active_llm_consent


def _label_for_run(run: HypothesisRun) -> str:
    if run.mode == "mock":
        return "演示模式 · Mock 生成，非真实模型"
    return f"{run.model} 生成 · 请自行核对"


def get_latest_run(
    db: Session, user_id: str, event_id: str
) -> HypothesisRun | None:
    return db.execute(
        select(HypothesisRun)
        .where(
            HypothesisRun.user_id == user_id,
            HypothesisRun.event_id == event_id,
        )
        .order_by(HypothesisRun.created_at.desc(), HypothesisRun.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def get_run_items(db: Session, run_id: str) -> list[Hypothesis]:
    return list(
        db.execute(
            select(Hypothesis)
            .where(Hypothesis.run_id == run_id)
            .order_by(Hypothesis.order_index, Hypothesis.created_at)
        ).scalars()
    )


def to_hypothesis_read(item: Hypothesis) -> HypothesisRead:
    return HypothesisRead(
        id=item.id,
        name=item.name,
        description=item.description,
        why_compatible=item.why_compatible,
        missing_info=item.missing_info,
        gentle_question=item.gentle_question,
        order_index=item.order_index,
    )


def build_hypotheses_read(
    db: Session,
    user_id: str,
    event_id: str,
    narrative: Narrative | None,
    policy_version: str,
    analysis_context: AnalysisContext | None = None,
) -> HypothesesRead:
    run = get_latest_run(db, user_id, event_id)
    if run is None:
        return HypothesesRead(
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
    current_fingerprint = (
        analysis_context.fingerprint if analysis_context else None
    )
    stale = bool(
        narrative is not None
        and run.narrative_hash
        != hashlib.sha256(narrative.content.encode("utf-8")).hexdigest()
    ) or run.analysis_fingerprint != current_fingerprint
    return HypothesesRead(
        run=HypothesisRunRead(
            id=run.id,
            provider=run.provider,
            model=run.model,
            mode=run.mode,
            is_ai_generated=run.is_ai_generated,
            label=_label_for_run(run),
            prompt_version=run.prompt_version,
            created_at=as_utc(run.created_at),
        ),
        items=[to_hypothesis_read(item) for item in items],
        stale=stale,
        llm_consent=has_active_llm_consent(
            db, user_id, event_id, policy_version
        ),
        consent_policy_version=policy_version,
        narrative_updated_at=as_utc(narrative.updated_at) if narrative else None,
    )


def save_hypotheses(
    db: Session,
    user_id: str,
    event_id: str,
    narrative: Narrative,
    result: HypothesisResult,
    policy_version: str,
    analysis_context: AnalysisContext | None = None,
) -> HypothesesRead:
    try:
        db.execute(
            delete(UnderstandingReflection).where(
                UnderstandingReflection.user_id == user_id,
                UnderstandingReflection.event_id == event_id,
            )
        )
        db.execute(
            delete(HypothesisReflection).where(
                HypothesisReflection.user_id == user_id,
                HypothesisReflection.event_id == event_id,
            )
        )
        db.execute(
            delete(HypothesisRun).where(
                HypothesisRun.user_id == user_id,
                HypothesisRun.event_id == event_id,
            )
        )
        run = HypothesisRun(
            event_id=event_id,
            user_id=user_id,
            narrative_id=narrative.id,
            narrative_hash=hashlib.sha256(
                narrative.content.encode("utf-8")
            ).hexdigest(),
            analysis_run_id=(
                analysis_context.run_id if analysis_context else None
            ),
            analysis_fingerprint=(
                analysis_context.fingerprint if analysis_context else None
            ),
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
                Hypothesis(
                    run_id=run.id,
                    name=item.name,
                    description=item.description,
                    why_compatible=item.why_compatible,
                    missing_info=item.missing_info,
                    gentle_question=item.gentle_question,
                    order_index=index,
                )
            )
        db.commit()
        db.refresh(run)
    except Exception:
        db.rollback()
        raise

    return build_hypotheses_read(
        db,
        user_id,
        event_id,
        narrative,
        policy_version,
        analysis_context,
    )
