from __future__ import annotations

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models import (
    AnalysisItem,
    AnalysisRun,
    Event,
    EventParticipant,
    Hypothesis,
    HypothesisRun,
    Narrative,
    ParticipantNarrative,
    User,
    utcnow,
)
from app.schemas.demo import DEMO_PARTNER_EXAMPLE, DEMO_PARTNER_NAME, DemoSeedRead
from app.schemas.invites import InviteAcceptResponse, SharingPayload
from app.services.events import get_owned_event
from app.services.invites import (
    accept_invite,
    get_active_participant,
    save_participant_narrative,
    save_sharing,
)

_CANDIDATE_TITLE = "【虚构演示】临时取消的周末见面"
_INSUFFICIENT_TITLE = "【虚构演示】信息不足的取消"

_A_TEXT = (
    "我们约好周末见面，她当天取消了。我有点失落，猜测她可能没有把"
    "这次见面当回事。我希望她有困难时能提前和我说。"
)
_ANALYSIS = [
    ("fact", "她在当天取消了见面。", "她当天取消了"),
    ("inference", "我猜测她可能没有把这次见面当回事。", "没有把这次见面当回事"),
    ("expectation", "我希望她能提前说明困难。", "希望她有困难时能提前和我说"),
    ("unknown", "她当天具体发生了什么，我还不知道。", None),
]


def _snapshot(**values: str) -> str:
    return json.dumps(values, ensure_ascii=False)


def _find_existing(
    db: Session, owner_id: str, title: str, variant: str
) -> Event | None:
    # Recognize fixtures created before demo_case was stored.
    old_fixture = select(AnalysisRun.id).where(
        AnalysisRun.event_id == Event.id, AnalysisRun.provider == "demo-fixture"
    ).exists()
    return db.execute(
        select(Event).where(
            Event.owner_id == owner_id,
            (Event.demo_case == variant)
            | ((Event.title == title) & Event.demo_case.is_(None) & old_fixture),
        ).order_by(Event.created_at)
    ).scalars().first()


def _demo_user(db: Session) -> User:
    user = db.execute(
        select(User).where(User.display_name == DEMO_PARTNER_NAME).order_by(User.created_at, User.id)
    ).scalars().first()
    if user is None:
        user = User(display_name=DEMO_PARTNER_NAME)
        db.add(user)
        db.flush()
    return user


def require_demo_mode() -> None:
    if not get_settings().demo_mode:
        raise AppError(
            "DEMO_DISABLED",
            "当前环境未启用虚构演示数据。",
            status_code=403,
        )


def _guided_event(db: Session, owner_id: str, event_id: str) -> Event:
    require_demo_mode()
    event = get_owned_event(db, owner_id, event_id)
    if event.demo_case != "guided":
        raise AppError("DEMO_EVENT_REQUIRED", "请从完整演示入口创建虚构事件。", status_code=403)
    return event


def join_as_demo_partner(
    db: Session, owner_id: str, event_id: str, token: str
) -> InviteAcceptResponse:
    event = _guided_event(db, owner_id, event_id)
    participant = get_active_participant(db, event.id)
    user = db.get(User, participant.user_id) if participant else _demo_user(db)
    if user is None or user.display_name != DEMO_PARTNER_NAME:
        raise AppError("SHARED_FLOW_ACTIVE", "已有参与者加入。", status_code=409)
    return accept_invite(db, user.id, token, expected_event_id=event.id)


def share_as_demo_partner(
    db: Session, owner_id: str, event_id: str, sharing: SharingPayload
) -> None:
    event = _guided_event(db, owner_id, event_id)
    participant = get_active_participant(db, event.id)
    user = db.get(User, participant.user_id) if participant else None
    if user is None or user.display_name != DEMO_PARTNER_NAME:
        raise AppError("DEMO_PARTNER_REQUIRED", "请先让虚构参与者接受邀请。", status_code=409)
    save_participant_narrative(db, user.id, event.id, DEMO_PARTNER_EXAMPLE)
    save_sharing(db, user.id, event.id, sharing)


def seed_demo_event(
    db: Session, owner_id: str, variant: str
) -> DemoSeedRead:
    require_demo_mode()
    if not get_settings().seeded_demo_available:
        raise AppError(
            "DEMO_SEEDED_RESULTS_DISABLED",
            "当前评委入口使用实时生成，请从完整演示开始。",
            status_code=403,
        )
    title = _CANDIDATE_TITLE if variant == "candidate" else _INSUFFICIENT_TITLE
    existing = _find_existing(db, owner_id, title, variant)
    if existing is not None:
        if existing.demo_case is None:
            existing.demo_case = variant
            db.commit()
        return DemoSeedRead(
            event_id=existing.id,
            variant=variant,
            path=f"/events/{existing.id}/diff",
            label=(
                "预置虚构演示 · 规则候选关联，不是实时 AI"
                if variant == "candidate"
                else "预置虚构演示 · 信息不足状态，不是实时 AI"
            ),
        )

    event = Event(
        owner_id=owner_id,
        demo_case=variant,
        title=title,
        purpose=(
            "评委快速体验：理解变化卡（候选关联）。"
            if variant == "candidate"
            else "评委快速体验：信息不足时保持克制。"
        ),
        feeling="失落、有点生气，也有点不敢再提。",
        relationship_type="朋友",
    )
    db.add(event)
    db.flush()

    narrative = Narrative(
        event_id=event.id,
        user_id=owner_id,
        content=_A_TEXT,
    )
    db.add(narrative)
    db.flush()
    narrative_hash = hashlib.sha256(_A_TEXT.encode("utf-8")).hexdigest()

    run = AnalysisRun(
        event_id=event.id,
        user_id=owner_id,
        narrative_id=narrative.id,
        narrative_hash=narrative_hash,
        provider="demo-fixture",
        model="fixture-v1",
        mode="mock",
        is_ai_generated=False,
        prompt_version="demo-v1",
    )
    db.add(run)
    db.flush()
    for index, (category, text, excerpt) in enumerate(_ANALYSIS):
        db.add(
            AnalysisItem(
                run_id=run.id,
                category=category,
                text=text,
                source_excerpt=excerpt,
                order_index=index,
                user_edited=False,
            )
        )

    if variant == "candidate":
        hypotheses = [
            (
                "对方遇到了临时困难，来不及解释。",
                "她可能被突发情况耽误，没来得及说明。",
                "叙述只说明当天取消，没有说明具体原因。",
                "她当天具体发生了什么。",
                "如果你愿意，可以告诉我当时的情况吗？",
            ),
            (
                "对这次见面的重视程度不同。",
                "你们可能对这次见面的重要程度有不同理解。",
                "叙述里有取消和失落，但没有双方对见面的期待说明。",
                "双方各自如何理解这次见面。",
                "这次见面对你来说意味着什么？",
            ),
            (
                "沟通方式出现错位。",
                "双方可能都在意这段关系，但表达方式不同。",
                "取消被理解成不在意，说明信息可能没有被完整表达。",
                "对方取消时的表达方式。",
                "如果我们下次遇到变动，你希望我怎么告诉你？",
            ),
        ]
        partner_memory = (
            "那天家里突然有急事，我很慌，只来得及取消，没来得及解释。"
        )
        partner_known = "我知道我们约好了周末见面。"
        partner_feelings = "着急，也有点抱歉。"
    else:
        hypotheses = [
            (
                "她不重视这次见面。",
                "她可能觉得这次见面不重要。",
                "叙述里只有取消，没有说明原因。",
                "她当天为什么取消。",
                "你愿意说说当时的情况吗？",
            ),
            (
                "对这次见面的重视程度不同。",
                "你们可能对这次见面的重要程度有不同理解。",
                "目前缺少双方对见面的期待说明。",
                "双方各自如何理解这次见面。",
                "这次见面对你来说意味着什么？",
            ),
            (
                "沟通方式出现错位。",
                "双方可能都在意这段关系，但表达方式不同。",
                "目前没有足够信息判断。",
                "对方取消时的表达方式。",
                "如果我们下次遇到变动，你希望我怎么告诉你？",
            ),
        ]
        partner_memory = "我那天取消了见面。"

    hyp_run = HypothesisRun(
        event_id=event.id,
        user_id=owner_id,
        narrative_id=narrative.id,
        narrative_hash=narrative_hash,
        analysis_run_id=run.id,
        analysis_fingerprint=None,
        provider="demo-fixture",
        model="fixture-v1",
        mode="mock",
        is_ai_generated=False,
        prompt_version="demo-v1",
    )
    db.add(hyp_run)
    db.flush()
    for index, (name, desc, why, missing, question) in enumerate(hypotheses):
        db.add(
            Hypothesis(
                run_id=hyp_run.id,
                name=name,
                description=desc,
                why_compatible=why,
                missing_info=missing,
                gentle_question=question,
                order_index=index,
            )
        )

    db.add(
        ParticipantNarrative(
            event_id=event.id,
            user_id=owner_id,
            memory="我记得我们约好周末见面，她当天取消了。",
            known_info="我知道我们约好了。",
            feelings="我有点失落。",
            hope="希望她能提前说。",
            share_memory=True,
            share_known_info=True,
            share_feelings=True,
            share_hope=True,
            shared_snapshot_json=_snapshot(
                memory="我记得我们约好周末见面，她当天取消了。",
                known_info="我知道我们约好了。",
                feelings="我有点失落。",
                hope="希望她能提前说。",
            ),
            shared_at=utcnow(),
        )
    )

    demo_user = _demo_user(db)
    db.add(
        EventParticipant(
            event_id=event.id,
            user_id=demo_user.id,
            invite_id=None,
            joined_at=utcnow(),
        )
    )
    db.add(
        ParticipantNarrative(
            event_id=event.id,
            user_id=demo_user.id,
            memory=partner_memory,
            known_info=(
                partner_known if variant == "candidate" else "我只知道取消了。"
            ),
            feelings=(
                partner_feelings if variant == "candidate" else "我有点抱歉。"
            ),
            hope="希望对方理解我当时的处境。",
            share_memory=True,
            share_known_info=variant == "candidate",
            share_feelings=variant == "candidate",
            share_hope=False,
            shared_snapshot_json=_snapshot(memory=partner_memory),
            shared_at=utcnow(),
        )
    )

    db.commit()
    return DemoSeedRead(
        event_id=event.id,
        variant=variant,
        path=f"/events/{event.id}/diff",
        label=(
            "预置虚构演示 · 规则候选关联，不是实时 AI"
            if variant == "candidate"
            else "预置虚构演示 · 信息不足状态，不是实时 AI"
        ),
    )
