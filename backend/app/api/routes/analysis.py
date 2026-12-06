from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.ai.factory import get_llm_client
from app.api.deps import get_current_session, require_csrf
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import SessionContext
from app.db.session import get_db
from app.schemas.analysis import (
    AnalysisItemRead,
    AnalysisItemUpdate,
    AnalysisRead,
    AnalysisRequest,
    NarrativeRead,
    NarrativeUpsert,
)
from app.services.analysis import (
    build_analysis_read,
    delete_analysis_item,
    save_analysis,
    to_item_read,
    update_analysis_item,
)
from app.services.consents import grant_llm_consent, revoke_llm_consent
from app.services.events import get_owned_event
from app.services.narratives import (
    get_narrative as get_narrative_record,
    to_narrative_read,
    upsert_narrative,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["analysis"])


@router.get("/events/{event_id}/narrative", response_model=NarrativeRead)
def read_narrative(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> NarrativeRead:
    get_owned_event(db, context.user.id, event_id)
    narrative = get_narrative_record(db, context.user.id, event_id)
    return to_narrative_read(narrative)


@router.put("/events/{event_id}/narrative", response_model=NarrativeRead)
def write_narrative(
    event_id: str,
    payload: NarrativeUpsert,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> NarrativeRead:
    get_owned_event(db, context.user.id, event_id)
    narrative = upsert_narrative(
        db, context.user.id, event_id, payload.content
    )
    return to_narrative_read(narrative)


@router.get("/events/{event_id}/analysis", response_model=AnalysisRead)
def read_analysis(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> AnalysisRead:
    get_owned_event(db, context.user.id, event_id)
    narrative = get_narrative_record(db, context.user.id, event_id)
    return build_analysis_read(
        db,
        context.user.id,
        event_id,
        narrative,
        get_settings().llm_policy_version,
    )


@router.post("/events/{event_id}/analysis", response_model=AnalysisRead)
async def generate_analysis(
    event_id: str,
    payload: AnalysisRequest,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> AnalysisRead:
    event = get_owned_event(db, context.user.id, event_id)
    narrative = get_narrative_record(db, context.user.id, event_id)
    if narrative is None or not narrative.content.strip():
        raise AppError(
            "NARRATIVE_REQUIRED",
            "请先在“事件经过”中写下要整理的内容。",
            status_code=400,
        )
    if not payload.consent:
        raise AppError(
            "LLM_CONSENT_REQUIRED",
            "需要先确认模型处理范围，才能生成整理结果。",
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
    result = await client.extract(narrative.content)
    logger.info(
        "analysis generated event=%s mode=%s items=%d",
        event.id,
        result.mode,
        len(result.items),
    )
    return save_analysis(
        db,
        context.user.id,
        event.id,
        narrative,
        result,
        settings.llm_policy_version,
    )


@router.delete("/events/{event_id}/llm-consent", status_code=204)
def revoke_llm_processing_consent(
    event_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    get_owned_event(db, context.user.id, event_id)
    revoke_llm_consent(db, context.user.id, event_id)
    return Response(status_code=204)


@router.patch(
    "/analysis-items/{item_id}",
    response_model=AnalysisItemRead,
)
def patch_analysis_item(
    item_id: str,
    payload: AnalysisItemUpdate,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> AnalysisItemRead:
    item = update_analysis_item(db, context.user.id, item_id, payload)
    return to_item_read(item)


@router.delete("/analysis-items/{item_id}", status_code=204)
def remove_analysis_item(
    item_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    delete_analysis_item(db, context.user.id, item_id)
    return Response(status_code=204)
