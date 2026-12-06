from __future__ import annotations

import hashlib

from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.schemas import ExpressionFeedback, ExpressionResult
from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import ExpressionCheck, Narrative
from app.schemas.worlds import ExpressionCheckRead, ExpressionCheckResponse
from app.services.analysis_context import AnalysisContext
from app.services.consents import has_active_llm_consent
from app.services.hypotheses import get_latest_run as get_latest_hypothesis_run


def _label_for_check(check: ExpressionCheck) -> str:
    if check.mode == "mock":
        return "演示模式 · Mock 生成，非真实模型"
    return f"{check.model} 生成 · 请自行核对"


def get_latest_check(
    db: Session, user_id: str, event_id: str
) -> ExpressionCheck | None:
    return db.execute(
        select(ExpressionCheck)
        .where(
            ExpressionCheck.user_id == user_id,
            ExpressionCheck.event_id == event_id,
        )
        .order_by(ExpressionCheck.created_at.desc(), ExpressionCheck.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def _is_stale(
    db: Session,
    user_id: str,
    event_id: str,
    check: ExpressionCheck,
    narrative: Narrative | None,
    analysis_context: AnalysisContext | None,
) -> bool:
    if narrative is None:
        return True
    if check.narrative_hash != hashlib.sha256(
        narrative.content.encode("utf-8")
    ).hexdigest():
        return True
    current_fingerprint = (
        analysis_context.fingerprint if analysis_context else None
    )
    if check.analysis_fingerprint != current_fingerprint:
        return True
    latest_run = get_latest_hypothesis_run(db, user_id, event_id)
    latest_id = latest_run.id if latest_run else None
    return check.hypotheses_run_id != latest_id


def build_expression_response(
    db: Session,
    user_id: str,
    event_id: str,
    narrative: Narrative | None,
    policy_version: str,
    analysis_context: AnalysisContext | None = None,
) -> ExpressionCheckResponse:
    check = get_latest_check(db, user_id, event_id)
    if check is None:
        return ExpressionCheckResponse(
            check=None,
            llm_consent=has_active_llm_consent(
                db, user_id, event_id, policy_version
            ),
            consent_policy_version=policy_version,
        )

    try:
        feedback = ExpressionFeedback.model_validate_json(check.feedback_json)
    except ValidationError as exc:
        raise AppError(
            "EXPRESSION_DATA_INVALID",
            "保存的表达反馈无法读取，请重新生成。",
            status_code=500,
        ) from exc

    return ExpressionCheckResponse(
        check=ExpressionCheckRead(
            id=check.id,
            draft_text=check.draft_text,
            feedback=feedback,
            provider=check.provider,
            model=check.model,
            mode=check.mode,
            is_ai_generated=check.is_ai_generated,
            label=_label_for_check(check),
            prompt_version=check.prompt_version,
            created_at=as_utc(check.created_at),
            stale=_is_stale(
                db, user_id, event_id, check, narrative, analysis_context
            ),
        ),
        llm_consent=has_active_llm_consent(
            db, user_id, event_id, policy_version
        ),
        consent_policy_version=policy_version,
    )


def save_expression_check(
    db: Session,
    user_id: str,
    event_id: str,
    narrative: Narrative,
    draft: str,
    result: ExpressionResult,
    hypotheses_run_id: str | None,
    policy_version: str,
    analysis_context: AnalysisContext | None = None,
) -> ExpressionCheckResponse:
    try:
        db.execute(
            delete(ExpressionCheck).where(
                ExpressionCheck.user_id == user_id,
                ExpressionCheck.event_id == event_id,
            )
        )
        check = ExpressionCheck(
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
            hypotheses_run_id=hypotheses_run_id,
            draft_text=draft,
            feedback_json=result.feedback.model_dump_json(),
            provider=result.provider,
            model=result.model,
            mode=result.mode,
            is_ai_generated=result.is_ai_generated,
            prompt_version=result.prompt_version,
        )
        db.add(check)
        db.commit()
        db.refresh(check)
    except Exception:
        db.rollback()
        raise

    return build_expression_response(
        db,
        user_id,
        event_id,
        narrative,
        policy_version,
        analysis_context,
    )
