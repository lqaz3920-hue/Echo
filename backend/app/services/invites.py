from __future__ import annotations

import hashlib
import json
import logging
import secrets
from datetime import datetime, timedelta

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import (
    Event,
    EventParticipant,
    Invite,
    Narrative,
    ParticipantNarrative,
    User,
    utcnow,
)
from app.ai.factory import get_llm_client
from app.core.config import get_settings
from app.schemas.demo import DEMO_PARTNER_EXAMPLE, DEMO_PARTNER_NAME
from app.schemas.invites import (
    InviteAcceptResponse,
    InviteCreated,
    InvitePreview,
    InviteStatusRead,
    ParticipantNarrativePayload,
    ParticipantNarrativeRead,
    PrefillItem,
    ShareDraftRead,
    ShareDraftRequest,
    SharePrefillHypothesis,
    SharePrefillRead,
    SharedNarrative,
    SharingPayload,
    TogetherRead,
)
from app.services.analysis import (
    get_latest_run as get_latest_analysis_run,
    get_run_items as get_analysis_items,
)
from app.services.analysis_context import build_analysis_context
from app.services.consents import (
    grant_share_draft_consent,
    has_active_share_draft_consent,
)
from app.services.hypotheses import (
    get_latest_run as get_latest_hypothesis_run,
    get_run_items as get_hypothesis_items,
)

ACTIVE = "active"
DEFERRED = "deferred"
ACCEPTED = "accepted"
DECLINED = "declined"
REVOKED = "revoked"
LEFT = "left"
EXPIRED = "expired"

_FIELD_NAMES = ("memory", "known_info", "feelings", "hope")
_SHARE_FIELDS = {
    "memory": "share_memory",
    "known_info": "share_known_info",
    "feelings": "share_feelings",
    "hope": "share_hope",
}

logger = logging.getLogger(__name__)


def hash_invite_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def effective_status(invite: Invite) -> str:
    if invite.status in {ACCEPTED, DECLINED, REVOKED, LEFT}:
        return invite.status
    if invite.expires_at <= utcnow():
        return EXPIRED
    return invite.status


def _invite_by_token(db: Session, token: str) -> Invite | None:
    return db.execute(
        select(Invite).where(Invite.token_hash == hash_invite_token(token))
    ).scalar_one_or_none()


def _invite_for_event(db: Session, event_id: str) -> Invite | None:
    return db.execute(
        select(Invite).where(Invite.event_id == event_id)
    ).scalar_one_or_none()


def _event(db: Session, event_id: str) -> Event | None:
    return db.get(Event, event_id)


def get_active_participant(
    db: Session, event_id: str, user_id: str | None = None
) -> EventParticipant | None:
    conditions = [
        EventParticipant.event_id == event_id,
        EventParticipant.left_at.is_(None),
    ]
    if user_id is not None:
        conditions.append(EventParticipant.user_id == user_id)
    return db.execute(
        select(EventParticipant).where(*conditions).limit(1)
    ).scalar_one_or_none()


def _last_participant(db: Session, event_id: str) -> EventParticipant | None:
    return db.execute(
        select(EventParticipant)
        .where(EventParticipant.event_id == event_id)
        .order_by(EventParticipant.joined_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def get_member_context(
    db: Session, event_id: str, user_id: str
) -> tuple[Event, str, EventParticipant | None]:
    event = _event(db, event_id)
    if event is None:
        raise AppError(
            "EVENT_NOT_FOUND",
            "事件不存在，或你没有访问权限。",
            status_code=404,
        )
    if event.owner_id == user_id:
        return event, "owner", None
    participant = get_active_participant(db, event_id, user_id)
    if participant is None:
        raise AppError(
            "EVENT_NOT_FOUND",
            "事件不存在，或你没有访问权限。",
            status_code=404,
        )
    return event, "participant", participant


def _owned_event(db: Session, user_id: str, event_id: str) -> Event:
    event = db.execute(
        select(Event).where(Event.id == event_id, Event.owner_id == user_id)
    ).scalar_one_or_none()
    if event is None:
        raise AppError(
            "EVENT_NOT_FOUND",
            "事件不存在，或你没有访问权限。",
            status_code=404,
        )
    return event


def create_or_rotate_invite(
    db: Session,
    user_id: str,
    event_id: str,
    estimated_minutes: int,
    expires_in_days: int,
) -> InviteCreated:
    event = _owned_event(db, user_id, event_id)
    if get_active_participant(db, event.id) is not None:
        raise AppError(
            "SHARED_FLOW_ACTIVE",
            "已经有一位参与者加入。请先在双人空间结束当前流程，再生成新邀请。",
            status_code=409,
        )

    token = secrets.token_urlsafe(32)
    now = utcnow()
    invite = _invite_for_event(db, event.id)
    if invite is None:
        invite = Invite(event_id=event.id)
        db.add(invite)
    invite.token_hash = hash_invite_token(token)
    invite.status = ACTIVE
    invite.estimated_minutes = estimated_minutes
    invite.expires_at = now + timedelta(days=expires_in_days)
    invite.accepted_user_id = None
    invite.accepted_at = None
    invite.declined_at = None
    invite.deferred_at = None
    invite.revoked_at = None
    invite.updated_at = now
    db.commit()
    db.refresh(invite)

    return InviteCreated(
        token=token,
        invite_path=f"/invite?token={token}",
        status=ACTIVE,
        estimated_minutes=invite.estimated_minutes,
        expires_at=as_utc(invite.expires_at),
    )


def get_invite_status(
    db: Session, user_id: str, event_id: str
) -> InviteStatusRead:
    event = _owned_event(db, user_id, event_id)
    invite = _invite_for_event(db, event.id)
    participant = get_active_participant(db, event.id)
    if invite is None:
        return InviteStatusRead(
            exists=False,
            participant_active=participant is not None,
            participant_joined_at=(
                as_utc(participant.joined_at) if participant else None
            ),
        )
    return InviteStatusRead(
        exists=True,
        status=effective_status(invite),
        estimated_minutes=invite.estimated_minutes,
        expires_at=as_utc(invite.expires_at),
        accepted_at=as_utc(invite.accepted_at) if invite.accepted_at else None,
        declined_at=as_utc(invite.declined_at) if invite.declined_at else None,
        revoked_at=as_utc(invite.revoked_at) if invite.revoked_at else None,
        participant_active=participant is not None,
        participant_joined_at=(
            as_utc(participant.joined_at) if participant else None
        ),
    )


def revoke_invite(db: Session, user_id: str, event_id: str) -> None:
    event = _owned_event(db, user_id, event_id)
    invite = _invite_for_event(db, event.id)
    if invite is None:
        raise AppError(
            "INVITE_NOT_FOUND",
            "还没有可撤销的邀请。",
            status_code=404,
        )
    if get_active_participant(db, event.id) is not None:
        raise AppError(
            "SHARED_FLOW_ACTIVE",
            "对方已经加入。请先在双人空间结束双人流程，再撤销或更换邀请。",
            status_code=409,
        )
    invite.status = REVOKED
    invite.revoked_at = utcnow()
    invite.accepted_user_id = None
    db.add(invite)
    db.commit()


def preview_invite(db: Session, token: str) -> InvitePreview:
    invite = _invite_by_token(db, token)
    if invite is None:
        return InvitePreview(
            status="not_found",
            valid=False,
            message="邀请不存在，可能已经被更换或删除。",
        )
    status = effective_status(invite)
    if status == ACCEPTED:
        return InvitePreview(
            status=status,
            valid=False,
            event_id=invite.event_id,
            message="这个邀请已经被接受。若你是参与者，可以进入双人空间继续。",
        )
    if status == DECLINED:
        return InvitePreview(
            status=status,
            valid=False,
            message="这个邀请已经被拒绝。发起人可以生成新的邀请。",
        )
    if status == REVOKED:
        return InvitePreview(
            status=status,
            valid=False,
            message="这个邀请已经被撤销。",
        )
    if status == LEFT:
        return InvitePreview(
            status=status,
            valid=False,
            message="这次双人流程已经结束。",
        )
    if status == EXPIRED:
        return InvitePreview(
            status=status,
            valid=False,
            message="这个邀请已经过期。发起人可以生成新的邀请。",
        )

    event = _event(db, invite.event_id)
    if event is None:
        return InvitePreview(
            status="not_found",
            valid=False,
            message="邀请对应的事件不存在。",
        )
    return InvitePreview(
        status=status,
        valid=True,
        event_id=event.id,
        event_title=event.title,
        purpose=event.purpose,
        estimated_minutes=invite.estimated_minutes,
        expires_at=as_utc(invite.expires_at),
        message="这是一个自愿参加的双人回看邀请。你可以接受、稍后再说或拒绝。",
    )


def accept_invite(
    db: Session, user_id: str, token: str, *, expected_event_id: str | None = None
) -> InviteAcceptResponse:
    invite = _invite_by_token(db, token)
    if invite is None or (expected_event_id and invite.event_id != expected_event_id):
        raise AppError(
            "INVITE_NOT_FOUND",
            "邀请不存在，可能已经被更换或删除。",
            status_code=404,
        )
    event = _event(db, invite.event_id)
    if event is None:
        raise AppError(
            "EVENT_NOT_FOUND",
            "邀请对应的事件不存在。",
            status_code=404,
        )
    if event.owner_id == user_id:
        raise AppError(
            "INVITE_OWNER_CANNOT_ACCEPT",
            "这是你创建的邀请。请把链接发给对方，由对方决定是否加入。",
            status_code=400,
        )

    status = effective_status(invite)
    if status == EXPIRED:
        raise AppError(
            "INVITE_EXPIRED",
            "这个邀请已经过期。请让发起人重新生成链接。",
            status_code=410,
        )
    if status in {DECLINED, REVOKED, LEFT}:
        raise AppError(
            "INVITE_NOT_ACTIVE",
            "这个邀请已经失效。请让发起人重新生成链接。",
            status_code=409,
        )
    if status == ACCEPTED:
        if invite.accepted_user_id == user_id:
            return InviteAcceptResponse(
                event_id=event.id,
                status=ACCEPTED,
                together_path=f"/events/{event.id}/together",
            )
        raise AppError(
            "INVITE_ALREADY_USED",
            "这个邀请已经被其他人接受。",
            status_code=409,
        )

    active = get_active_participant(db, event.id)
    if active is not None and active.user_id != user_id:
        raise AppError(
            "INVITE_ALREADY_USED",
            "这件事件已经有参与者加入。",
            status_code=409,
        )

    participant = db.execute(
        select(EventParticipant).where(
            EventParticipant.event_id == event.id,
            EventParticipant.user_id == user_id,
        )
    ).scalar_one_or_none()
    if participant is None:
        participant = EventParticipant(
            event_id=event.id,
            user_id=user_id,
            invite_id=invite.id,
        )
        db.add(participant)
    else:
        participant.invite_id = invite.id
        participant.left_at = None

    now = utcnow()
    invite.status = ACCEPTED
    invite.accepted_user_id = user_id
    invite.accepted_at = now
    invite.declined_at = None
    invite.deferred_at = None
    invite.revoked_at = None
    db.commit()

    return InviteAcceptResponse(
        event_id=event.id,
        status=ACCEPTED,
        together_path=f"/events/{event.id}/together",
    )


def decline_invite(db: Session, user_id: str, token: str) -> None:
    invite = _invite_by_token(db, token)
    if invite is None:
        raise AppError(
            "INVITE_NOT_FOUND",
            "邀请不存在，可能已经被更换或删除。",
            status_code=404,
        )
    event = _event(db, invite.event_id)
    if event is None:
        raise AppError(
            "EVENT_NOT_FOUND",
            "邀请对应的事件不存在。",
            status_code=404,
        )
    if event.owner_id == user_id:
        raise AppError(
            "INVITE_OWNER_CANNOT_DECLINE",
            "这是你创建的邀请，不能由发起人自己拒绝。",
            status_code=400,
        )
    status = effective_status(invite)
    if status == ACCEPTED:
        raise AppError(
            "INVITE_ALREADY_ACCEPTED",
            "这个邀请已经被接受。若想退出，请使用双人空间里的退出流程。",
            status_code=409,
        )
    if status in {REVOKED, LEFT, EXPIRED}:
        raise AppError(
            "INVITE_NOT_ACTIVE",
            "这个邀请已经失效。",
            status_code=409,
        )
    invite.status = DECLINED
    invite.declined_at = utcnow()
    invite.accepted_user_id = None
    db.add(invite)
    db.commit()


def defer_invite(db: Session, user_id: str, token: str) -> None:
    invite = _invite_by_token(db, token)
    if invite is None:
        raise AppError(
            "INVITE_NOT_FOUND",
            "邀请不存在，可能已经被更换或删除。",
            status_code=404,
        )
    event = _event(db, invite.event_id)
    if event is None or event.owner_id == user_id:
        raise AppError(
            "INVITE_NOT_ACTIVE",
            "这个邀请不能由当前会话稍后处理。",
            status_code=400,
        )
    status = effective_status(invite)
    if status not in {ACTIVE, DEFERRED}:
        raise AppError(
            "INVITE_NOT_ACTIVE",
            "这个邀请已经失效，不能稍后处理。",
            status_code=409,
        )
    invite.status = DEFERRED
    invite.deferred_at = utcnow()
    db.add(invite)
    db.commit()


def _clear_sharing_row(db: Session, event_id: str, user_id: str) -> None:
    narrative = get_participant_narrative(db, event_id, user_id)
    if narrative is None:
        return
    for name in _SHARE_FIELDS.values():
        setattr(narrative, name, False)
    narrative.shared_snapshot_json = None
    narrative.shared_at = None
    db.add(narrative)


def leave_shared_flow(db: Session, user_id: str, event_id: str) -> None:
    event = _event(db, event_id)
    if event is None:
        raise AppError(
            "EVENT_NOT_FOUND",
            "事件不存在，或你没有访问权限。",
            status_code=404,
        )
    if event.owner_id == user_id:
        raise AppError(
            "OWNER_MUST_END_FLOW",
            "发起人请使用“结束双人流程”。",
            status_code=400,
        )
    participant = get_active_participant(db, event.id, user_id)
    if participant is None:
        raise AppError(
            "PARTICIPANT_NOT_FOUND",
            "你当前没有加入这件事件的双人流程。",
            status_code=404,
        )
    now = utcnow()
    participant.left_at = now
    _clear_sharing_row(db, event.id, user_id)
    invite = _invite_for_event(db, event.id)
    if invite is not None and invite.accepted_user_id == user_id:
        invite.status = LEFT
        invite.revoked_at = now
    db.commit()


def end_shared_flow(db: Session, user_id: str, event_id: str) -> None:
    event = _owned_event(db, user_id, event_id)
    participant = get_active_participant(db, event.id)
    if participant is None:
        raise AppError(
            "PARTICIPANT_NOT_FOUND",
            "当前没有进行中的双人流程。",
            status_code=404,
        )
    now = utcnow()
    participant.left_at = now
    _clear_sharing_row(db, event.id, participant.user_id)
    _clear_sharing_row(db, event.id, event.owner_id)
    invite = _invite_for_event(db, event.id)
    if invite is not None:
        invite.status = LEFT
        invite.revoked_at = now
    db.commit()


def _to_narrative_read(
    narrative: ParticipantNarrative | None,
) -> ParticipantNarrativeRead:
    if narrative is None:
        return ParticipantNarrativeRead()
    return ParticipantNarrativeRead(
        memory=narrative.memory,
        known_info=narrative.known_info,
        feelings=narrative.feelings,
        hope=narrative.hope,
        share_memory=narrative.share_memory,
        share_known_info=narrative.share_known_info,
        share_feelings=narrative.share_feelings,
        share_hope=narrative.share_hope,
        shared_at=as_utc(narrative.shared_at) if narrative.shared_at else None,
        updated_at=as_utc(narrative.updated_at),
    )


def get_participant_narrative(
    db: Session, event_id: str, user_id: str
) -> ParticipantNarrative | None:
    return db.execute(
        select(ParticipantNarrative).where(
            ParticipantNarrative.event_id == event_id,
            ParticipantNarrative.user_id == user_id,
        )
    ).scalar_one_or_none()


def _partner_shared(
    narrative: ParticipantNarrative | None,
) -> SharedNarrative | None:
    if narrative is None or not narrative.shared_snapshot_json:
        return None
    try:
        raw = json.loads(narrative.shared_snapshot_json)
        if not isinstance(raw, dict):
            raise ValueError("snapshot must be object")
        values = {name: raw.get(name) for name in _FIELD_NAMES}
        return SharedNarrative(
            **values,
            shared_at=as_utc(narrative.shared_at)
            if narrative.shared_at
            else as_utc(narrative.updated_at),
        )
    except (ValueError, TypeError, ValidationError) as exc:
        raise AppError(
            "SHARED_DATA_INVALID",
            "保存的共享内容无法读取，请让对方重新确认分享范围。",
            status_code=500,
        ) from exc


def get_together(db: Session, user_id: str, event_id: str) -> TogetherRead:
    event, role, _ = get_member_context(db, event_id, user_id)
    invite = _invite_for_event(db, event.id)
    active = get_active_participant(db, event.id)
    last = _last_participant(db, event.id)

    if role == "owner":
        partner_user_id = active.user_id if active else None
    else:
        partner_user_id = event.owner_id

    own = get_participant_narrative(db, event.id, user_id)
    partner = (
        get_participant_narrative(db, event.id, partner_user_id)
        if partner_user_id
        else None
    )
    own_saved = _own_version_saved(own)
    partner_available = bool(
        partner and partner.shared_snapshot_json
    )
    guided_demo = get_settings().demo_mode and event.demo_case == "guided"
    demo_partner = None
    if guided_demo and role == "owner" and active:
        participant_user = db.get(User, active.user_id)
        if participant_user and participant_user.display_name == DEMO_PARTNER_NAME:
            demo_partner = DEMO_PARTNER_EXAMPLE

    return TogetherRead(
        event_id=event.id,
        event_title=event.title,
        event_purpose=event.purpose,
        role=role,
        estimated_minutes=invite.estimated_minutes if invite else 15,
        invite_status=effective_status(invite) if invite else None,
        invite_expires_at=as_utc(invite.expires_at) if invite else None,
        participant_active=active is not None,
        participant_left=bool(last and last.left_at),
        me=_to_narrative_read(own),
        partner_shared=(
            _partner_shared(partner) if own_saved else None
        ),
        partner_shared_available=partner_available,
        demo_case=event.demo_case,
        demo_version_example=DEMO_PARTNER_EXAMPLE if guided_demo and role == "participant" else None,
        demo_partner_example=demo_partner,
    )


def _own_version_saved(narrative: ParticipantNarrative | None) -> bool:
    return bool(
        narrative
        and any(
            getattr(narrative, name).strip() for name in _FIELD_NAMES
        )
    )


def save_participant_narrative(
    db: Session,
    user_id: str,
    event_id: str,
    payload: ParticipantNarrativePayload,
) -> ParticipantNarrativeRead:
    event, _, _ = get_member_context(db, event_id, user_id)
    narrative = get_participant_narrative(db, event.id, user_id)
    if narrative is None:
        narrative = ParticipantNarrative(
            event_id=event.id,
            user_id=user_id,
        )
        db.add(narrative)

    changed = any(
        getattr(narrative, name) != getattr(payload, name)
        for name in _FIELD_NAMES
    )
    for name in _FIELD_NAMES:
        setattr(narrative, name, getattr(payload, name))

    if changed:
        narrative.share_memory = False
        narrative.share_known_info = False
        narrative.share_feelings = False
        narrative.share_hope = False
        narrative.shared_snapshot_json = None
        narrative.shared_at = None

    db.commit()
    db.refresh(narrative)
    return _to_narrative_read(narrative)


def save_sharing(
    db: Session,
    user_id: str,
    event_id: str,
    payload: SharingPayload,
) -> ParticipantNarrativeRead:
    event, _, _ = get_member_context(db, event_id, user_id)
    narrative = get_participant_narrative(db, event.id, user_id)
    if narrative is None or not any(
        getattr(narrative, name).strip() for name in _FIELD_NAMES
    ):
        raise AppError(
            "NARRATIVE_REQUIRED",
            "请先填写自己的版本，再选择分享范围。",
            status_code=400,
        )

    selected: dict[str, str] = {}
    for name in _FIELD_NAMES:
        share = getattr(payload, _SHARE_FIELDS[name])
        value = getattr(narrative, name)
        if share and not value.strip():
            raise AppError(
                "SHARE_FIELD_EMPTY",
                "选中的分享内容不能为空，请补充或取消该字段。",
                status_code=400,
            )
        setattr(narrative, _SHARE_FIELDS[name], share)
        if share:
            selected[name] = value

    if selected:
        narrative.shared_snapshot_json = json.dumps(
            selected, ensure_ascii=False
        )
        narrative.shared_at = utcnow()
    else:
        narrative.shared_snapshot_json = None
        narrative.shared_at = None

    db.commit()
    db.refresh(narrative)
    return _to_narrative_read(narrative)


def revoke_sharing(db: Session, user_id: str, event_id: str) -> None:
    event, _, _ = get_member_context(db, event_id, user_id)
    narrative = get_participant_narrative(db, event.id, user_id)
    if narrative is None:
        return
    narrative.share_memory = False
    narrative.share_known_info = False
    narrative.share_feelings = False
    narrative.share_hope = False
    narrative.shared_snapshot_json = None
    narrative.shared_at = None
    db.commit()


_PREFILL_LABELS = {
    "fact": "我记得 / 我观察到的",
    "inference": "当时的推测",
    "expectation": "当时的期待",
    "unknown": "仍然未知",
}


def _own_single_narrative(
    db: Session, user_id: str, event_id: str
) -> Narrative | None:
    return db.execute(
        select(Narrative).where(
            Narrative.event_id == event_id,
            Narrative.user_id == user_id,
        )
    ).scalar_one_or_none()


def build_share_prefill(
    db: Session, user_id: str, event_id: str
) -> SharePrefillRead:
    event, role, _ = get_member_context(db, event_id, user_id)
    narrative = _own_single_narrative(db, user_id, event.id)
    analysis_run = get_latest_analysis_run(db, user_id, event.id)
    items = get_analysis_items(db, analysis_run.id) if analysis_run else []
    hypothesis_run = get_latest_hypothesis_run(db, user_id, event.id)
    hypotheses = (
        get_hypothesis_items(db, hypothesis_run.id)
        if hypothesis_run
        else []
    )
    content = narrative.content.strip() if narrative else ""
    return SharePrefillRead(
        event_id=event.id,
        exists=bool(content),
        narrative_excerpt=content[:800],
        event_feeling=event.feeling,
        items=[
            PrefillItem(
                category=item.category,
                label=_PREFILL_LABELS[item.category],
                text=item.text,
                source_excerpt=item.source_excerpt,
            )
            for item in items
        ],
        hypotheses=[
            SharePrefillHypothesis(id=item.id, name=item.name)
            for item in hypotheses
        ],
        note=(
            "这些内容仍然只有你自己能看到。挑选或修改后，仍需要在保存"
            "版本时再次确认分享范围，才会产生对方可见的快照。"
            + ("" if content else "你还没有保存单人整理，也可以直接重新写。")
        ),
    )


async def build_share_draft(
    db: Session,
    user_id: str,
    event_id: str,
    payload: ShareDraftRequest,
) -> ShareDraftRead:
    event, role, _ = get_member_context(db, event_id, user_id)
    narrative = _own_single_narrative(db, user_id, event.id)
    if narrative is None or not narrative.content.strip():
        raise AppError(
            "NARRATIVE_REQUIRED",
            "还没有可复用的单人整理。请先写下事件经过，或直接重新填写。",
            status_code=400,
        )
    if not payload.consent:
        raise AppError(
            "LLM_CONSENT_REQUIRED",
            "需要先确认发送给模型的内容范围，才能生成分享草稿。",
            status_code=400,
        )
    settings = get_settings()
    grant_share_draft_consent(
        db, user_id, event.id, settings.llm_policy_version
    )
    analysis_context = build_analysis_context(db, user_id, event.id)
    client = get_llm_client(settings)
    result = await client.draft_share(
        narrative.content,
        analysis_context.text if analysis_context else None,
    )
    logger.info(
        "share draft event=%s role=%s mode=%s analysis_items=%d",
        event.id,
        role,
        result.mode,
        analysis_context.item_count if analysis_context else 0,
    )
    return ShareDraftRead(
        memory=result.memory,
        known_info=result.known_info,
        feelings=result.feelings,
        hope=result.hope,
        provider=result.provider,
        model=result.model,
        mode=result.mode,
        is_ai_generated=result.is_ai_generated,
        label=result.label,
        prompt_version=result.prompt_version,
        share_draft_consent=has_active_share_draft_consent(
            db, user_id, event.id, settings.llm_policy_version
        ),
        consent_policy_version=settings.llm_policy_version,
    )
