from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.factory import get_llm_client
from app.api.deps import get_current_session, require_csrf
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import SessionContext
from app.db.session import get_db
from app.schemas.worlds import (
    ExpressionCheckResponse,
    ExpressionRequest,
    HypothesesRead,
    HypothesisRequest,
)
from app.services.consents import grant_llm_consent
from app.services.events import get_owned_event
from app.services.analysis_context import build_analysis_context
from app.services.expressions import (
    build_expression_response,
    save_expression_check,
)
from app.services.hypotheses import (
    build_hypotheses_read,
    get_latest_run as get_latest_hypothesis_run,
    get_run_items as get_hypothesis_items,
    save_hypotheses,
)
from app.services.narratives import get_narrative as get_narrative_record

logger = logging.getLogger(__name__)
router = APIRouter(tags=["worlds"])


def _require_narrative(db: Session, user_id: str, event_id: str):
    narrative = get_narrative_record(db, user_id, event_id)
    if narrative is None or not narrative.content.strip():
        raise AppError(
            "NARRATIVE_REQUIRED",
            "请先保存事件经过，再生成可能世界或表达反馈。",
            status_code=400,
        )
    return narrative


@router.get("/events/{event_id}/hypotheses", response_model=HypothesesRead)
def read_hypotheses(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> HypothesesRead:
    get_owned_event(db, context.user.id, event_id)
    narrative = get_narrative_record(db, context.user.id, event_id)
    analysis_context = build_analysis_context(
        db, context.user.id, event_id
    )
    return build_hypotheses_read(
        db,
        context.user.id,
        event_id,
        narrative,
        get_settings().llm_policy_version,
        analysis_context,
    )


@router.post("/events/{event_id}/hypotheses", response_model=HypothesesRead)
async def generate_hypotheses(
    event_id: str,
    payload: HypothesisRequest,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> HypothesesRead:
    event = get_owned_event(db, context.user.id, event_id)
    narrative = _require_narrative(db, context.user.id, event.id)
    if not payload.consent:
        raise AppError(
            "LLM_CONSENT_REQUIRED",
            "需要先确认模型处理范围，才能生成可能世界。",
            status_code=400,
        )

    settings = get_settings()
    grant_llm_consent(
        db,
        context.user.id,
        event.id,
        settings.llm_policy_version,
    )
    client = get_llm_client(settings)
    analysis_context = build_analysis_context(
        db, context.user.id, event.id
    )
    result = await client.generate_hypotheses(
        narrative.content,
        analysis_context.text if analysis_context else None,
    )
    logger.info(
        "hypotheses generated event=%s mode=%s items=%d analysis_items=%d",
        event.id,
        result.mode,
        len(result.items),
        analysis_context.item_count if analysis_context else 0,
    )
    return save_hypotheses(
        db,
        context.user.id,
        event.id,
        narrative,
        result,
        settings.llm_policy_version,
        analysis_context,
    )


@router.get(
    "/events/{event_id}/expression-check",
    response_model=ExpressionCheckResponse,
)
def read_expression_check(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> ExpressionCheckResponse:
    get_owned_event(db, context.user.id, event_id)
    narrative = get_narrative_record(db, context.user.id, event_id)
    analysis_context = build_analysis_context(
        db, context.user.id, event_id
    )
    return build_expression_response(
        db,
        context.user.id,
        event_id,
        narrative,
        get_settings().llm_policy_version,
        analysis_context,
    )


@router.post(
    "/events/{event_id}/expression-check",
    response_model=ExpressionCheckResponse,
)
async def create_expression_check(
    event_id: str,
    payload: ExpressionRequest,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ExpressionCheckResponse:
    event = get_owned_event(db, context.user.id, event_id)
    narrative = _require_narrative(db, context.user.id, event.id)
    if not payload.consent:
        raise AppError(
            "LLM_CONSENT_REQUIRED",
            "需要先确认模型处理范围，才能进行表达压力测试。",
            status_code=400,
        )

    settings = get_settings()
    grant_llm_consent(
        db,
        context.user.id,
        event.id,
        settings.llm_policy_version,
    )

    hypothesis_run = get_latest_hypothesis_run(
        db, context.user.id, event.id
    )
    hypotheses = (
        get_hypothesis_items(db, hypothesis_run.id)
        if hypothesis_run
        else []
    )
    names = [item.name for item in hypotheses]
    analysis_context = build_analysis_context(
        db, context.user.id, event.id
    )

    client = get_llm_client(settings)
    result = await client.check_expression(
        narrative.content,
        payload.draft,
        names,
        analysis_context.text if analysis_context else None,
    )
    logger.info(
        "expression check event=%s mode=%s points=%d analysis_items=%d",
        event.id,
        result.mode,
        len(result.feedback.points),
        analysis_context.item_count if analysis_context else 0,
    )
    return save_expression_check(
        db,
        context.user.id,
        event.id,
        narrative,
        payload.draft,
        result,
        hypothesis_run.id if hypothesis_run else None,
        settings.llm_policy_version,
        analysis_context,
    )
