from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import (
    Event,
    ExperienceCard,
    LongTermObservation,
    ParticipantNarrative,
    utcnow,
)
from app.schemas.experience import (
    ExperienceCardRead,
    ExperienceCardSave,
    ExperienceCardUpdate,
    LongTermObservationRead,
    ObservationListResponse,
    ObservationSourceCard,
    SharedContextRead,
)
from app.services.analysis import get_latest_run as get_latest_analysis_run
from app.services.analysis import get_run_items as get_analysis_items
from app.services.diff import build_diff
from app.services.invites import get_member_context, get_participant_narrative
from app.services.understanding import build_understanding

_CARD_FIELDS = (
    "noticed",
    "inference",
    "feeling_expectation",
    "new_info",
    "open_questions",
    "helpful_action",
    "takeaway",
    "next_action",
)

_SHARED_FIELD_LABELS = {
    "memory": "我记得的经过",
    "known_info": "当时我知道的信息",
    "feelings": "我的感受",
    "hope": "我希望对方了解的内容",
}

_THEMES = [
    (
        "reply_uncertainty",
        "回复不明确或等待回应时的不安",
        ("没回", "未回", "回复", "消息", "已读", "等待", "不确定"),
    ),
    (
        "cancel_change",
        "约定临时变化",
        ("取消", "改约", "改期", "临时", "爽约", "变动"),
    ),
    (
        "self_blame",
        "反复检查自己是否做得不够",
        ("是不是我", "我的问题", "自责", "不够好", "反省", "反思"),
    ),
    (
        "expression_feelings",
        "表达感受和期待",
        ("感受", "表达", "说清楚", "沟通", "期待"),
    ),
    (
        "boundaries",
        "边界和退出空间",
        ("边界", "拒绝", "不舒服", "停止", "退出", "空间"),
    ),
]


def _load_json(raw: str, fallback: Any) -> Any:
    try:
        return json.loads(raw) if raw else fallback
    except (json.JSONDecodeError, TypeError) as exc:
        raise AppError(
            "EXPERIENCE_CARD_DATA_INVALID",
            "保存的经验卡数据无法读取，请重试。",
            status_code=500,
        ) from exc


def _owned_card(db: Session, user_id: str, card_id: str) -> ExperienceCard:
    card = db.execute(
        select(ExperienceCard).where(
            ExperienceCard.id == card_id,
            ExperienceCard.user_id == user_id,
        )
    ).scalar_one_or_none()
    if card is None:
        raise AppError(
            "EXPERIENCE_CARD_NOT_FOUND",
            "经验卡不存在，或你没有访问权限。",
            status_code=404,
        )
    return card


def _event(db: Session, event_id: str) -> Event:
    event = db.get(Event, event_id)
    if event is None:
        raise AppError(
            "EVENT_NOT_FOUND",
            "事件不存在，或你没有访问权限。",
            status_code=404,
        )
    return event


def _join(items: list[str]) -> str:
    return "\n".join(item for item in items if item.strip())


def _shared_refs(card: ExperienceCard) -> list[dict[str, str]]:
    raw = _load_json(card.shared_refs_json, [])
    if not isinstance(raw, list):
        return []
    refs: list[dict[str, str]] = []
    for item in raw:
        if isinstance(item, dict) and isinstance(item.get("field"), str):
            refs.append(
                {
                    "field": item["field"],
                    "hash": str(item.get("hash") or ""),
                }
            )
    return refs


def _shared_context(
    db: Session, card: ExperienceCard
) -> tuple[list[SharedContextRead], list[str]]:
    refs = _shared_refs(card)
    if not refs:
        return [], []
    try:
        diff = build_diff(db, card.user_id, card.event_id)
    except AppError:
        return [], sorted({_SHARED_FIELD_LABELS.get(ref["field"], ref["field"]) for ref in refs})
    role = diff.role
    fields = {field.key: field for field in diff.fields}
    context: list[SharedContextRead] = []
    invalid: list[str] = []
    for ref in refs:
        field = fields.get(ref["field"])
        if field is None:
            invalid.append(_SHARED_FIELD_LABELS.get(ref["field"], ref["field"]))
            continue
        partner_text = (
            field.participant_text if role == "owner" else field.owner_text
        )
        if not partner_text:
            invalid.append(_SHARED_FIELD_LABELS.get(ref["field"], ref["field"]))
            continue
        current_hash = hashlib.sha256(partner_text.encode("utf-8")).hexdigest()
        if ref["hash"] and ref["hash"] != current_hash:
            invalid.append(_SHARED_FIELD_LABELS.get(ref["field"], ref["field"]))
            continue
        context.append(
            SharedContextRead(
                field=ref["field"],
                label=_SHARED_FIELD_LABELS.get(ref["field"], ref["field"]),
                text=partner_text,
                shared_at=(
                    diff.participant_shared_at
                    if role == "owner"
                    else diff.owner_shared_at
                ),
            )
        )
    return context, sorted(set(invalid))


def to_card_read(db: Session, card: ExperienceCard) -> ExperienceCardRead:
    event = _event(db, card.event_id)
    sources = _load_json(card.field_sources_json, {})
    if not isinstance(sources, dict):
        sources = {}
    refs = [ref["field"] for ref in _shared_refs(card)]
    context, invalid = _shared_context(db, card)
    return ExperienceCardRead(
        id=card.id,
        event_id=card.event_id,
        event_title=event.title,
        status=card.status,
        title=card.title,
        noticed=card.noticed,
        inference=card.inference,
        feeling_expectation=card.feeling_expectation,
        new_info=card.new_info,
        open_questions=card.open_questions,
        helpful_action=card.helpful_action,
        takeaway=card.takeaway,
        next_action=card.next_action,
        field_sources=sources,
        shared_refs=refs,
        shared_context=context,
        invalid_shared_refs=invalid,
        shared_reflection_decision=card.shared_reflection_decision,
        shared_reflection_note=card.shared_reflection_note,
        allow_long_term=card.allow_long_term,
        generation_mode=card.generation_mode,
        is_ai_generated=card.is_ai_generated,
        label=card.label,
        confirmed_at=as_utc(card.confirmed_at) if card.confirmed_at else None,
        saved_at=as_utc(card.saved_at) if card.saved_at else None,
        created_at=as_utc(card.created_at),
        updated_at=as_utc(card.updated_at),
    )


def get_card(db: Session, user_id: str, card_id: str) -> ExperienceCardRead:
    return to_card_read(db, _owned_card(db, user_id, card_id))


_DECISION_TAKEAWAY = {
    "adjust": "我原来的理解可能需要调整，愿意把对方分享的新情况放进来。",
    "unsure": "我还不确定原来的理解是否仍然成立，愿意保留多种可能。",
    "different": "我仍然有自己的理解；对方分享的内容提供了新的信息，但没有直接改变我的看法。",
    "skip": "我暂时不想评价这条信息是否改变了我的理解。",
}

_DECISION_REFLECTION = {
    "adjust": "update",
    "unsure": "uncertain",
    "different": "not_helpful",
    "skip": "skip",
}


def _create_understanding_draft(
    db: Session, user_id: str, event: Event
) -> ExperienceCardRead:
    insight = build_understanding(db, user_id, event.id)
    card_data = insight.card
    shared_refs: list[dict[str, str]] = []
    inference = ""
    new_info = ""
    takeaway = ""
    open_questions = "这条信息改变了什么、没有改变什么？还有哪些问题需要我自己确认？"
    decision = insight.decision

    if card_data is not None and insight.status == "ready":
        hypothesis_name = card_data.hypothesis_name.rstrip("。！？!?；;，,")
        inference = (
            f"我当时的理解：{hypothesis_name}。"
            f"{card_data.hypothesis_description}"
        )
        new_info = (
            "我重新核对了自己之前的理解，并查看了对方当前愿意分享的内容。"
            "对方的说法提供了新的信息，但不能直接证明我的理解是对还是错。"
        )
        if decision:
            new_info += _DECISION_TAKEAWAY[decision]
            takeaway = _DECISION_TAKEAWAY[decision]
        shared_refs = [
            {
                "field": card_data.partner_field,
                "hash": hashlib.sha256(
                    (card_data.partner_text or "").encode("utf-8")
                ).hexdigest(),
            }
        ]
    else:
        new_info = (
            "这次还没有足够的授权内容来关联我之前的理解。"
            "我可以先记录自己确定的部分，之后再决定是否补充。"
        )

    sources = {
        "noticed": "none",
        "inference": "understanding" if inference else "none",
        "feeling_expectation": "none",
        "new_info": "rules",
        "open_questions": "rules",
        "helpful_action": "none",
        "takeaway": "rules" if takeaway else "none",
        "next_action": "none",
    }
    card = ExperienceCard(
        event_id=event.id,
        user_id=user_id,
        status="draft",
        title=event.title,
        noticed="",
        inference=inference,
        feeling_expectation="",
        new_info=new_info,
        open_questions=open_questions,
        helpful_action="",
        takeaway=takeaway,
        next_action="",
        field_sources_json=json.dumps(sources, ensure_ascii=False),
        shared_refs_json=json.dumps(shared_refs, ensure_ascii=False),
        shared_reflection_decision=(
            _DECISION_REFLECTION.get(decision) if decision else None
        ),
        generation_mode="rules",
        is_ai_generated=False,
        label="规则草稿 · 非 AI 分析",
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return to_card_read(db, card)


def create_draft(
    db: Session,
    user_id: str,
    event_id: str,
    source: str = "analysis",
) -> ExperienceCardRead:
    event, _, _ = get_member_context(db, event_id, user_id)
    if source == "understanding":
        return _create_understanding_draft(db, user_id, event)
    analysis_run = get_latest_analysis_run(db, user_id, event.id)
    items = get_analysis_items(db, analysis_run.id) if analysis_run else []
    by_category: dict[str, list[str]] = {}
    for item in items:
        by_category.setdefault(item.category, []).append(item.text)

    noticed = _join(by_category.get("fact", []))
    inference = _join(by_category.get("inference", []))
    feelings = _join(by_category.get("expectation", []))
    if event.feeling.strip():
        feelings = (
            f"当时写下的感受：{event.feeling.strip()}"
            + (f"\n当时写下的期待：{feelings}" if feelings else "")
        )
    open_questions = _join(by_category.get("unknown", []))
    if not open_questions:
        open_questions = "还有哪些信息是我当时不知道、现在也还没有确认的？"

    sources = {
        "noticed": "rules" if noticed else "none",
        "inference": "rules" if inference else "none",
        "feeling_expectation": "rules" if feelings else "none",
        "new_info": "none",
        "open_questions": "rules",
        "helpful_action": "none",
        "takeaway": "none",
        "next_action": "none",
    }
    card = ExperienceCard(
        event_id=event.id,
        user_id=user_id,
        status="draft",
        title=event.title,
        noticed=noticed,
        inference=inference,
        feeling_expectation=feelings,
        new_info="",
        open_questions=open_questions,
        helpful_action="",
        takeaway="",
        next_action="",
        field_sources_json=json.dumps(sources, ensure_ascii=False),
        shared_refs_json="[]",
        generation_mode="rules",
        is_ai_generated=False,
        label="规则草稿 · 非 AI 分析",
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return to_card_read(db, card)


def update_card(
    db: Session,
    user_id: str,
    card_id: str,
    payload: ExperienceCardUpdate,
) -> ExperienceCardRead:
    card = _owned_card(db, user_id, card_id)
    changes = payload.model_dump(exclude_unset=True)
    sources = _load_json(card.field_sources_json, {})
    if not isinstance(sources, dict):
        sources = {}
    for field in _CARD_FIELDS:
        if field in changes:
            value = changes[field] or ""
            if getattr(card, field) != value:
                setattr(card, field, value)
                sources[field] = "user"

    if "shared_refs" in changes:
        requested = changes["shared_refs"] or []
        if requested:
            try:
                diff = build_diff(db, user_id, card.event_id)
            except AppError:
                diff = None
            if diff is None:
                raise AppError(
                    "SHARED_REFERENCE_UNAVAILABLE",
                    "当前没有可引用的对方分享内容。",
                    status_code=400,
                )
            fields = {field.key: field for field in diff.fields}
            refs: list[dict[str, str]] = []
            for field_name in requested:
                field = fields.get(field_name)
                partner_text = (
                    field.participant_text
                    if diff.role == "owner"
                    else field.owner_text
                ) if field else None
                if not partner_text:
                    raise AppError(
                        "SHARED_REFERENCE_UNAVAILABLE",
                        "选中的分享字段当前不可用，可能已被撤回或修改。",
                        status_code=400,
                    )
                refs.append(
                    {
                        "field": field_name,
                        "hash": hashlib.sha256(
                            partner_text.encode("utf-8")
                        ).hexdigest(),
                    }
                )
            card.shared_refs_json = json.dumps(refs, ensure_ascii=False)
        else:
            card.shared_refs_json = "[]"

    if "shared_reflection_decision" in changes:
        card.shared_reflection_decision = changes[
            "shared_reflection_decision"
        ]
    if "shared_reflection_note" in changes:
        card.shared_reflection_note = changes["shared_reflection_note"] or ""

    card.field_sources_json = json.dumps(sources, ensure_ascii=False)
    db.add(card)
    db.commit()
    db.refresh(card)
    if card.status == "saved":
        recompute_observations(db, user_id)
    return to_card_read(db, card)


def save_card(
    db: Session, user_id: str, card_id: str, payload: ExperienceCardSave
) -> ExperienceCardRead:
    card = _owned_card(db, user_id, card_id)
    if not any(getattr(card, field).strip() for field in _CARD_FIELDS):
        raise AppError(
            "EXPERIENCE_CARD_EMPTY",
            "请至少填写一项内容，再保存为长期记录。",
            status_code=400,
        )
    now = utcnow()
    card.status = "saved"
    card.allow_long_term = payload.allow_long_term
    card.saved_at = now
    card.confirmed_at = now
    db.add(card)
    db.commit()
    db.refresh(card)
    recompute_observations(db, user_id)
    return to_card_read(db, card)


def delete_card(db: Session, user_id: str, card_id: str) -> None:
    card = _owned_card(db, user_id, card_id)
    db.delete(card)
    db.commit()
    recompute_observations(db, user_id)


def list_event_cards(
    db: Session, user_id: str, event_id: str
) -> list[ExperienceCardRead]:
    get_member_context(db, event_id, user_id)
    cards = list(
        db.execute(
            select(ExperienceCard)
            .where(
                ExperienceCard.event_id == event_id,
                ExperienceCard.user_id == user_id,
            )
            .order_by(ExperienceCard.created_at.desc())
        ).scalars()
    )
    return [to_card_read(db, card) for card in cards]


def list_user_cards(db: Session, user_id: str) -> list[ExperienceCardRead]:
    cards = list(
        db.execute(
            select(ExperienceCard)
            .where(ExperienceCard.user_id == user_id)
            .order_by(ExperienceCard.created_at.desc())
        ).scalars()
    )
    return [to_card_read(db, card) for card in cards]


def _theme_matches(card: ExperienceCard, keywords: tuple[str, ...]) -> bool:
    text = "\n".join(
        getattr(card, field)
        for field in (
            "noticed",
            "inference",
            "feeling_expectation",
            "open_questions",
            "takeaway",
            "next_action",
        )
    )
    return any(keyword in text for keyword in keywords)


def recompute_observations(db: Session, user_id: str) -> None:
    cards = list(
        db.execute(
            select(ExperienceCard)
            .where(
                ExperienceCard.user_id == user_id,
                ExperienceCard.status == "saved",
                ExperienceCard.allow_long_term.is_(True),
            )
            .order_by(ExperienceCard.created_at.desc())
        ).scalars()
    )
    candidates: dict[str, list[ExperienceCard]] = {}
    for theme_key, _label, keywords in _THEMES:
        matched = [card for card in cards if _theme_matches(card, keywords)]
        if len(matched) >= 2:
            candidates[theme_key] = matched

    existing = {
        observation.theme_key: observation
        for observation in db.execute(
            select(LongTermObservation).where(
                LongTermObservation.user_id == user_id
            )
        ).scalars()
    }
    labels = {key: label for key, label, _ in _THEMES}

    for theme_key, matched in candidates.items():
        source_ids = [card.id for card in matched]
        observation = existing.get(theme_key)
        if observation is not None and observation.status == "dismissed":
            continue
        if observation is None:
            observation = LongTermObservation(
                user_id=user_id,
                theme_key=theme_key,
                text="",
                source_card_ids_json="[]",
                sample_count=0,
                status="pending",
                generated_by="rules",
            )
            db.add(observation)
        old_ids = _load_json(observation.source_card_ids_json, [])
        observation.text = (
            f"在最近 {len(matched)} 件你主动保存并允许长期观察的经历里，"
            f"有 {len(matched)} 件提到「{labels[theme_key]}」。"
            "这只是一个待确认的重复观察，是否符合你的感受？"
        )
        observation.source_card_ids_json = json.dumps(source_ids)
        observation.sample_count = len(matched)
        if (
            observation.status in {"accepted", "watching"}
            and old_ids != source_ids
        ):
            observation.status = "pending"
        observation.updated_at = utcnow()

    for theme_key, observation in existing.items():
        if theme_key not in candidates and observation.status != "dismissed":
            db.delete(observation)

    db.commit()


def _observation_read(
    db: Session, observation: LongTermObservation
) -> LongTermObservationRead:
    ids = _load_json(observation.source_card_ids_json, [])
    ids = [item for item in ids if isinstance(item, str)] if isinstance(ids, list) else []
    cards = (
        list(
            db.execute(
                select(ExperienceCard).where(
                    ExperienceCard.id.in_(ids),
                    ExperienceCard.user_id == observation.user_id,
                )
            ).scalars()
        )
        if ids
        else []
    )
    by_id = {card.id: card for card in cards}
    sources = [
        ObservationSourceCard(
            id=card_id,
            title=by_id[card_id].title,
            event_id=by_id[card_id].event_id,
        )
        for card_id in ids
        if card_id in by_id
    ]
    return LongTermObservationRead(
        id=observation.id,
        theme_key=observation.theme_key,
        text=observation.text,
        sample_count=observation.sample_count,
        status=observation.status,
        source_cards=sources,
        created_at=as_utc(observation.created_at),
        updated_at=as_utc(observation.updated_at),
    )


def list_observations(db: Session, user_id: str) -> ObservationListResponse:
    recompute_observations(db, user_id)
    observations = list(
        db.execute(
            select(LongTermObservation)
            .where(
                LongTermObservation.user_id == user_id,
                LongTermObservation.status != "dismissed",
            )
            .order_by(LongTermObservation.updated_at.desc())
        ).scalars()
    )
    return ObservationListResponse(
        items=[_observation_read(db, item) for item in observations]
    )


def update_observation(
    db: Session, user_id: str, observation_id: str, status: str
) -> LongTermObservationRead:
    observation = db.execute(
        select(LongTermObservation).where(
            LongTermObservation.id == observation_id,
            LongTermObservation.user_id == user_id,
        )
    ).scalar_one_or_none()
    if observation is None:
        raise AppError(
            "OBSERVATION_NOT_FOUND",
            "观察不存在，或你没有访问权限。",
            status_code=404,
        )
    observation.status = status
    observation.updated_at = utcnow()
    db.add(observation)
    db.commit()
    db.refresh(observation)
    return _observation_read(db, observation)


def dismiss_observation(db: Session, user_id: str, observation_id: str) -> None:
    observation = db.execute(
        select(LongTermObservation).where(
            LongTermObservation.id == observation_id,
            LongTermObservation.user_id == user_id,
        )
    ).scalar_one_or_none()
    if observation is None:
        raise AppError(
            "OBSERVATION_NOT_FOUND",
            "观察不存在，或你没有访问权限。",
            status_code=404,
        )
    observation.status = "dismissed"
    observation.text = ""
    observation.source_card_ids_json = "[]"
    observation.sample_count = 0
    observation.updated_at = utcnow()
    db.add(observation)
    db.commit()
