from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_session, require_csrf
from app.core.security import SessionContext
from app.db.session import get_db
from app.schemas.invites import (
    InviteAcceptResponse,
    InviteCreated,
    InviteCreate,
    InvitePreview,
    InviteStatusRead,
    InviteTokenRequest,
    ParticipantNarrativePayload,
    ParticipantNarrativeRead,
    ShareDraftRead,
    ShareDraftRequest,
    SharePrefillRead,
    SharingPayload,
    TogetherRead,
)
from app.services.invites import (
    accept_invite,
    build_share_draft,
    build_share_prefill,
    create_or_rotate_invite,
    decline_invite,
    defer_invite,
    end_shared_flow,
    get_invite_status,
    get_together,
    leave_shared_flow,
    preview_invite,
    revoke_invite,
    revoke_sharing,
    save_participant_narrative,
    save_sharing,
)

router = APIRouter(tags=["invites"])


@router.post(
    "/events/{event_id}/invite",
    response_model=InviteCreated,
    status_code=201,
)
def create_event_invite(
    event_id: str,
    payload: InviteCreate,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> InviteCreated:
    return create_or_rotate_invite(
        db,
        context.user.id,
        event_id,
        payload.estimated_minutes,
        payload.expires_in_days,
    )


@router.get(
    "/events/{event_id}/invite",
    response_model=InviteStatusRead,
)
def read_event_invite(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> InviteStatusRead:
    return get_invite_status(db, context.user.id, event_id)


@router.delete("/events/{event_id}/invite", status_code=204)
def remove_event_invite(
    event_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    revoke_invite(db, context.user.id, event_id)
    return Response(status_code=204)


@router.post("/invites/preview", response_model=InvitePreview)
def preview_public_invite(
    payload: InviteTokenRequest,
    db: Session = Depends(get_db),
) -> InvitePreview:
    return preview_invite(db, payload.token)


@router.post("/invites/accept", response_model=InviteAcceptResponse)
def accept_public_invite(
    payload: InviteTokenRequest,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> InviteAcceptResponse:
    return accept_invite(db, context.user.id, payload.token)


@router.post("/invites/decline", status_code=204)
def decline_public_invite(
    payload: InviteTokenRequest,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    decline_invite(db, context.user.id, payload.token)
    return Response(status_code=204)


@router.post("/invites/defer", status_code=204)
def defer_public_invite(
    payload: InviteTokenRequest,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    defer_invite(db, context.user.id, payload.token)
    return Response(status_code=204)


@router.get("/events/{event_id}/together", response_model=TogetherRead)
def read_together(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> TogetherRead:
    return get_together(db, context.user.id, event_id)


@router.get(
    "/events/{event_id}/share-prefill",
    response_model=SharePrefillRead,
)
def read_share_prefill(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> SharePrefillRead:
    return build_share_prefill(db, context.user.id, event_id)


@router.post(
    "/events/{event_id}/share-draft",
    response_model=ShareDraftRead,
)
async def create_share_draft(
    event_id: str,
    payload: ShareDraftRequest,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ShareDraftRead:
    return await build_share_draft(
        db, context.user.id, event_id, payload
    )


@router.put(
    "/events/{event_id}/participant-narrative",
    response_model=ParticipantNarrativeRead,
)
def write_participant_narrative(    event_id: str,
    payload: ParticipantNarrativePayload,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ParticipantNarrativeRead:
    return save_participant_narrative(
        db, context.user.id, event_id, payload
    )


@router.put(
    "/events/{event_id}/sharing",
    response_model=ParticipantNarrativeRead,
)
def write_sharing(
    event_id: str,
    payload: SharingPayload,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ParticipantNarrativeRead:
    return save_sharing(db, context.user.id, event_id, payload)


@router.delete("/events/{event_id}/sharing", status_code=204)
def remove_sharing(
    event_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    revoke_sharing(db, context.user.id, event_id)
    return Response(status_code=204)


@router.post("/events/{event_id}/leave", status_code=204)
def leave_together(
    event_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    leave_shared_flow(db, context.user.id, event_id)
    return Response(status_code=204)


@router.post("/events/{event_id}/end-shared", status_code=204)
def end_together(
    event_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    end_shared_flow(db, context.user.id, event_id)
    return Response(status_code=204)
