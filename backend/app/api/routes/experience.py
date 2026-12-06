from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_session, require_csrf
from app.core.security import SessionContext
from app.db.session import get_db
from app.schemas.experience import (
    ExperienceCardDraftRequest,
    ExperienceCardListResponse,
    ExperienceCardRead,
    ExperienceCardSave,
    ExperienceCardUpdate,
    ObservationListResponse,
    ObservationUpdate,
    LongTermObservationRead,
    RememberDecisionPayload,
    RememberedObservationList,
    RememberedObservationRead,
    FollowUpFeedbackPayload,
    FollowUpFeedbackRead,
    ZhihuReferenceCreate,
    ZhihuReferenceListResponse,
    ZhihuReferenceRead,
)
from app.services.experience_cards import (
    create_draft,
    delete_card,
    dismiss_observation,
    get_card,
    list_event_cards,
    list_observations,
    list_user_cards,
    save_card,
    update_card,
    update_observation,
)
from app.services.remembered import (
    answer_prompt,
    build_prompts,
    list_answers,
)
from app.services.follow_up import (
    delete_feedback,
    get_feedback,
    upsert_feedback,
)
from app.services.zhihu_refs import (
    add_reference,
    delete_reference,
    list_references,
)

router = APIRouter(tags=["experience"])


@router.post(
    "/events/{event_id}/experience-cards/draft",
    response_model=ExperienceCardRead,
    status_code=201,
)
def create_experience_card_draft(
    event_id: str,
    payload: ExperienceCardDraftRequest = Body(
        default=ExperienceCardDraftRequest()
    ),
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ExperienceCardRead:
    return create_draft(
        db, context.user.id, event_id, payload.source
    )


@router.get(
    "/events/{event_id}/experience-cards",
    response_model=ExperienceCardListResponse,
)
def read_event_experience_cards(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> ExperienceCardListResponse:
    return ExperienceCardListResponse(
        items=list_event_cards(db, context.user.id, event_id)
    )


@router.get("/experience-cards", response_model=ExperienceCardListResponse)
def read_experience_cards(
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> ExperienceCardListResponse:
    return ExperienceCardListResponse(
        items=list_user_cards(db, context.user.id)
    )


@router.get(
    "/experience-cards/{card_id}", response_model=ExperienceCardRead
)
def read_experience_card(
    card_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> ExperienceCardRead:
    return get_card(db, context.user.id, card_id)


@router.patch(
    "/experience-cards/{card_id}", response_model=ExperienceCardRead
)
def patch_experience_card(
    card_id: str,
    payload: ExperienceCardUpdate,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ExperienceCardRead:
    return update_card(db, context.user.id, card_id, payload)


@router.post(
    "/experience-cards/{card_id}/save", response_model=ExperienceCardRead
)
def save_experience_card(
    card_id: str,
    payload: ExperienceCardSave,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ExperienceCardRead:
    return save_card(db, context.user.id, card_id, payload)


@router.delete("/experience-cards/{card_id}", status_code=204)
def remove_experience_card(
    card_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    delete_card(db, context.user.id, card_id)
    return Response(status_code=204)


@router.get(
    "/insights/observations", response_model=ObservationListResponse
)
def read_observations(
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> ObservationListResponse:
    return list_observations(db, context.user.id)


@router.patch(
    "/insights/observations/{observation_id}",
    response_model=LongTermObservationRead,
)
def patch_observation(
    observation_id: str,
    payload: ObservationUpdate,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> LongTermObservationRead:
    return update_observation(
        db, context.user.id, observation_id, payload.status
    )


@router.delete("/insights/observations/{observation_id}", status_code=204)
def remove_observation(
    observation_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    dismiss_observation(db, context.user.id, observation_id)
    return Response(status_code=204)


@router.get(
    "/events/{event_id}/remembered-prompts",
    response_model=RememberedObservationList,
)
def read_remembered_prompts(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> RememberedObservationList:
    """新事件中，基于用户确认过的观察给出可否定、可追溯的提示。"""
    return build_prompts(db, context.user.id, event_id)


@router.post(
    "/events/{event_id}/remembered-prompts/{observation_id}",
    response_model=RememberedObservationRead,
)
def answer_remembered_prompt(
    event_id: str,
    observation_id: str,
    payload: RememberDecisionPayload,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> RememberedObservationRead:
    return answer_prompt(
        db, context.user.id, event_id, observation_id, payload
    )


@router.get(
    "/events/{event_id}/remembered-prompts/answers",
    response_model=list[RememberedObservationRead],
)
def read_remembered_answers(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> list[RememberedObservationRead]:
    return list_answers(db, context.user.id, event_id)


@router.get(
    "/events/{event_id}/follow-up",
    response_model=FollowUpFeedbackRead | None,
)
def read_follow_up(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    """读取沟通后反馈；未填写时返回 null，不假装有数据。"""
    return get_feedback(db, context.user.id, event_id)


@router.put(
    "/events/{event_id}/follow-up",
    response_model=FollowUpFeedbackRead,
)
def write_follow_up(
    event_id: str,
    payload: FollowUpFeedbackPayload,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> FollowUpFeedbackRead:
    return upsert_feedback(db, context.user.id, event_id, payload)


@router.delete("/events/{event_id}/follow-up", status_code=204)
def remove_follow_up(
    event_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    delete_feedback(db, context.user.id, event_id)
    return Response(status_code=204)


@router.post(
    "/events/{event_id}/zhihu-references",
    response_model=ZhihuReferenceRead,
    status_code=201,
)
def create_zhihu_reference(
    event_id: str,
    payload: ZhihuReferenceCreate,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ZhihuReferenceRead:
    return add_reference(
        db, context.user.id, event_id, payload.title, payload.url
    )


@router.get(
    "/events/{event_id}/zhihu-references",
    response_model=ZhihuReferenceListResponse,
)
def read_zhihu_references(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> ZhihuReferenceListResponse:
    return ZhihuReferenceListResponse(
        items=list_references(db, context.user.id, event_id)
    )


@router.delete("/zhihu-references/{ref_id}", status_code=204)
def remove_zhihu_reference(
    ref_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    delete_reference(db, context.user.id, ref_id)
    return Response(status_code=204)
