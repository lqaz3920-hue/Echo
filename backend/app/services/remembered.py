"""跨事件提示：让用户确认过的长期观察在新事件中重新出现。

设计边界（全部硬性遵守）：
  1. 只使用用户自己保存、勾选长期观察、且已被用户确认（accepted / watching）
     的 observation；
  2. 只读取当前用户自己的事件与叙述，绝不读取对方未分享内容；
  3. 提示措辞是“可能值得观察”，不下人格结论，不预测对方心理；
  4. 每条提示都必须能回溯到来源经验卡；
  5. 用户可以回答“这次相似 / 这次不同 / 不确定 / 不要再使用”；
  6. 来源经验卡被删除、取消授权，或观察被删除/放弃后，提示立即消失；
  7. 同一条提示对同一事件只问一次，回答后不再重复出现。
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import (
    Event,
    ExperienceCard,
    LongTermObservation,
    Narrative,
    RememberedObservation,
    utcnow,
)
from app.schemas.experience import (
    RememberedObservationList,
    RememberedObservationRead,
    RememberedObservationSource,
    RememberedPrompt,
    RememberDecisionPayload,
)
from app.services.experience_cards import _THEMES, recompute_observations

# 只有用户明确表示“愿意记住”或“继续观察”的观察才参与跨事件提示。
_PROMPTABLE_STATUS = {"accepted", "watching"}

_DECISION_LABEL = {
    "similar": "这次也相似",
    "different": "这次不一样",
    "unsure": "先不确定",
    "muted": "不再使用这条记忆",
}


@dataclass(frozen=True)
class _Theme:
    key: str
    label: str
    keywords: tuple[str, ...]


_THEME_BY_KEY: dict[str, _Theme] = {
    key: _Theme(key=key, label=label, keywords=keywords)
    for key, label, keywords in _THEMES
}


def _load_ids(raw: str) -> list[str]:
    try:
        value = json.loads(raw) if raw else []
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _event_text(db: Session, user_id: str, event_id: str) -> str:
    """当前用户自己在这个事件里写下的文字，用于判断主题是否相关。"""
    narrative = db.execute(
        select(Narrative).where(
            Narrative.event_id == event_id, Narrative.user_id == user_id
        )
    ).scalar_one_or_none()
    return narrative.content if narrative else ""


def _prompt_text(theme: _Theme) -> str:
    return (
        f"你之前提到过，在「{theme.label}」这件事上，你有一些自己的体会。"
        "这次也有类似的感觉吗，还是这次不一样？"
    )


def _source_cards(
    db: Session, user_id: str, observation: LongTermObservation
) -> list[ExperienceCard]:
    """只返回当前仍然有效（已保存、仍允许长期观察）的来源卡。"""
    ids = _load_ids(observation.source_card_ids_json)
    if not ids:
        return []
    rows = list(
        db.execute(
            select(ExperienceCard).where(
                ExperienceCard.id.in_(ids),
                ExperienceCard.user_id == user_id,
                ExperienceCard.status == "saved",
                ExperienceCard.allow_long_term.is_(True),
            )
        ).scalars()
    )
    by_id = {card.id: card for card in rows}
    return [by_id[card_id] for card_id in ids if card_id in by_id]


def _answered_ids(db: Session, user_id: str, event_id: str) -> set[str]:
    return set(
        db.execute(
            select(RememberedObservation.observation_id).where(
                RememberedObservation.user_id == user_id,
                RememberedObservation.event_id == event_id,
            )
        ).scalars()
    )


def build_prompts(
    db: Session, user_id: str, event_id: str
) -> RememberedObservationList:
    """为当前事件生成跨事件提示。

    没有可用观察、没有相关主题、或都已经回答过时，返回空列表并说明原因，
    不强行造一条提示。
    """
    event = db.get(Event, event_id)
    if event is None or event.owner_id != user_id:
        raise AppError(
            "EVENT_NOT_FOUND", "事件不存在，或你没有访问权限。", status_code=404
        )

    # 先按当前经验卡状态重算，避免孤儿观察。
    recompute_observations(db, user_id)

    observations = list(
        db.execute(
            select(LongTermObservation).where(
                LongTermObservation.user_id == user_id,
                LongTermObservation.status.in_(_PROMPTABLE_STATUS),
            )
        ).scalars()
    )
    answered = _answered_ids(db, user_id, event_id)
    text = _event_text(db, user_id, event_id)

    # 用户在这个事件里已经回答过一次，就不再追问第二条：
    # 一次经历只问一个问题，避免变成问卷。
    if answered:
        return RememberedObservationList(
            items=[],
            note="这件事里你已经回答过一次了。如果你想再看，可以到「我的关系经验」里重新确认观察。",
        )

    prompts: list[RememberedPrompt] = []
    for observation in observations:
        if observation.id in answered:
            continue
        theme = _THEME_BY_KEY.get(observation.theme_key)
        if theme is None:
            continue
        sources = _source_cards(db, user_id, observation)
        if not sources:
            # 来源全部失效，不提示。
            continue
        # 主题与当前事件文字相关时才提示；文字相同不代表事实相同，仅作相关性提示。
        if text and not any(word in text for word in theme.keywords):
            continue
        prompts.append(
            RememberedPrompt(
                observation_id=observation.id,
                theme_label=theme.label,
                prompt=_prompt_text(theme),
                source_cards=[
                    RememberedObservationSource(
                        id=card.id,
                        title=card.title,
                        event_id=card.event_id,
                        takeaway=card.takeaway.strip(),
                    )
                    for card in sources
                ],
                based_on="rules",
                label="规则提示 · 来自你确认过的经验卡",
                caveat=(
                    "这只是把你说过的话再提一次，用来帮你回想。"
                    "它不代表这次情况相同，也不说明对方的想法。"
                ),
            )
        )
        # 一个事件最多问一条，避免变成问卷。
        break

    remaining = len([o for o in observations if o.id not in answered])
    if prompts:
        note = "这条提示来自你自己保存并确认过的经验卡。你可以说这次不一样，也可以让它不再出现。"
    elif remaining == 0:
        note = (
            "还没有可用于提示的长期观察。你需要在「我的关系经验」里确认至少一条观察，"
            "它才会在新的经历里出现。"
        )
    else:
        note = "你确认过的观察里，暂时没有和这次事件明显相关的主题。不强行关联。"

    return RememberedObservationList(items=prompts, note=note)


def answer_prompt(
    db: Session,
    user_id: str,
    event_id: str,
    observation_id: str,
    payload: RememberDecisionPayload,
) -> RememberedObservationRead:
    event = db.get(Event, event_id)
    if event is None or event.owner_id != user_id:
        raise AppError(
            "EVENT_NOT_FOUND", "事件不存在，或你没有访问权限。", status_code=404
        )

    observation = db.execute(
        select(LongTermObservation).where(
            LongTermObservation.id == observation_id,
            LongTermObservation.user_id == user_id,
        )
    ).scalar_one_or_none()
    if observation is None:
        raise AppError(
            "OBSERVATION_NOT_FOUND", "观察不存在，或你没有访问权限。", status_code=404
        )
    if observation.status not in _PROMPTABLE_STATUS:
        raise AppError(
            "OBSERVATION_NOT_PROMPTABLE",
            "这条观察当前没有在长期使用中，无法据此记录。",
            status_code=409,
        )

    record = db.execute(
        select(RememberedObservation).where(
            RememberedObservation.observation_id == observation_id,
            RememberedObservation.event_id == event_id,
        )
    ).scalar_one_or_none()

    note = (payload.note or "").strip()[:2000]
    if record is None:
        record = RememberedObservation(
            user_id=user_id,
            event_id=event_id,
            observation_id=observation_id,
            decision=payload.decision,
            note=note,
        )
    else:
        record.decision = payload.decision
        record.note = note
        record.updated_at = utcnow()
    db.add(record)

    if payload.decision == "muted":
        # 用户级关闭：该观察不再参与任何新事件的提示。
        observation.status = "dismissed"
        observation.updated_at = utcnow()
        db.add(observation)

    db.commit()
    db.refresh(record)
    return _to_read(db, record)


def _to_read(db: Session, record: RememberedObservation) -> RememberedObservationRead:
    observation = db.get(LongTermObservation, record.observation_id)
    theme = _THEME_BY_KEY.get(observation.theme_key) if observation else None
    sources = (
        _source_cards(db, record.user_id, observation) if observation else []
    )
    return RememberedObservationRead(
        id=record.id,
        event_id=record.event_id,
        observation_id=record.observation_id,
        theme_label=theme.label if theme else "已删除的观察",
        decision=record.decision,
        decision_label=_DECISION_LABEL.get(record.decision, record.decision),
        note=record.note,
        source_cards=[
            RememberedObservationSource(
                id=card.id,
                title=card.title,
                event_id=card.event_id,
                takeaway=card.takeaway.strip(),
            )
            for card in sources
        ],
        created_at=as_utc(record.created_at),
        updated_at=as_utc(record.updated_at),
    )


def list_answers(
    db: Session, user_id: str, event_id: str
) -> list[RememberedObservationRead]:
    event = db.get(Event, event_id)
    if event is None or event.owner_id != user_id:
        raise AppError(
            "EVENT_NOT_FOUND", "事件不存在，或你没有访问权限。", status_code=404
        )
    rows = list(
        db.execute(
            select(RememberedObservation)
            .where(
                RememberedObservation.user_id == user_id,
                RememberedObservation.event_id == event_id,
            )
            .order_by(RememberedObservation.updated_at.desc())
        ).scalars()
    )
    return [_to_read(db, row) for row in rows]


def clear_answers(db: Session, user_id: str, event_id: str) -> None:
    """删除事件时一并清理，避免留下孤儿记录。"""
    db.execute(
        delete(RememberedObservation).where(
            RememberedObservation.user_id == user_id,
            RememberedObservation.event_id == event_id,
        )
    )
    db.commit()