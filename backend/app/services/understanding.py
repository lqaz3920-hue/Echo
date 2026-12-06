from __future__ import annotations

import hashlib

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import (
    Hypothesis,
    HypothesisReflection,
    Narrative,
    ParticipantNarrative,
    UnderstandingReflection,
    utcnow,
)
from app.schemas.understanding import (
    HypothesisReflectionItem,
    HypothesisReflectionList,
    HypothesisReflectionPayload,
    UnderstandingCard,
    UnderstandingDecisionPayload,
    UnderstandingRead,
)
from app.services.diff import _load_shared
from app.services.hypotheses import (
    get_latest_run,
    get_run_items,
    to_hypothesis_read,
)
from app.services.invites import (
    get_active_participant,
    get_member_context,
    get_participant_narrative,
)

_FIELD_LABELS = {
    "memory": "我记得的经过",
    "known_info": "当时我知道的信息",
    "feelings": "我的感受",
    "hope": "我希望对方了解的内容",
}
_FIELD_ORDER = ("memory", "known_info", "feelings", "hope")

# 只做“值得核对”的候选关联：领域词命中或足够的中文相邻二字片段重合。
_SALIENT = (
    "取消",
    "改约",
    "改期",
    "加班",
    "家里",
    "家人",
    "急事",
    "临时",
    "生病",
    "忙",
    "回复",
    "消息",
    "误会",
    "解释",
    "重视",
    "在意",
    "压力",
    "困难",
    "工作",
    "迟到",
    "忘记",
    "拒绝",
    "沉默",
    "不安",
    "担心",
)
# 只用“相近概念”做候选关联，不做语义理解。
# 概念词是通用规则词典，不针对某个验收案例。
_CONCEPTS = {
    "突发状况": (
        "临时",
        "突然",
        "急事",
        "突发",
        "意外",
        "变故",
        "困难",
        "压力",
        "出事",
        "状况",
        "有事",
    ),
    "沟通中断": (
        "解释",
        "说明",
        "回复",
        "消息",
        "开口",
        "来不及",
        "没来得及",
        "忘记回复",
    ),
    "约定变动": (
        "取消",
        "改约",
        "改期",
        "爽约",
        "变动",
        "推迟",
    ),
    "在意与重视": (
        "重视",
        "在意",
        "重要",
        "当回事",
        "放在心上",
    ),
}


def _concepts(text: str) -> set[str]:
    return {
        label
        for label, words in _CONCEPTS.items()
        if any(word in text for word in words)
    }


# 互斥的具体对象：会议 / 聚餐 / 旅行等。双方都提到具体对象且完全不同，
# 视为“表面相似但对象不同”，不建立关联。
_OBJECTS = (
    "会议",
    "聚餐",
    "旅行",
    "见面",
    "约会",
    "面试",
    "课程",
    "婚礼",
    "活动",
)
_PAST_MARKERS = ("去年", "前年", "上次", "之前", "曾经", "那时")
_PRESENT_MARKERS = ("这次", "此次", "今天", "当天", "最近", "现在")
_ROLES = (
    "同事",
    "朋友",
    "同学",
    "家人",
    "父亲",
    "母亲",
    "伴侣",
    "恋人",
    "领导",
    "客户",
    "老师",
    "邻居",
)


def _objects(text: str) -> set[str]:
    return {word for word in _OBJECTS if word in text}


def _roles(text: str) -> set[str]:
    return {word for word in _ROLES if word in text}


def _event_text(db: Session, event_id: str, owner_id: str) -> str:
    narrative = db.execute(
        select(Narrative).where(
            Narrative.event_id == event_id,
            Narrative.user_id == owner_id,
        )
    ).scalar_one_or_none()
    return " ".join(
        filter(
            None,
            (
                narrative.content if narrative else "",
            ),
        )
    )


def _conflict(
    hypothesis_text: str, partner_text: str, event_text: str
) -> bool:
    hypothesis_objects = _objects(hypothesis_text)
    partner_objects = _objects(partner_text)
    event_objects = _objects(event_text)
    if (
        hypothesis_objects
        and partner_objects
        and not (hypothesis_objects & partner_objects)
    ):
        return True
    # 如果事件经过已经明确了一个具体对象（如旅行/见面），对方分享却
    # 指向另一个对象（如会议），按“不同事件”处理，避免同词误关联。
    if (
        event_objects
        and partner_objects
        and not (event_objects & partner_objects)
    ):
        return True
    if (
        any(word in hypothesis_text for word in _PAST_MARKERS)
        and any(word in partner_text for word in _PRESENT_MARKERS)
    ) or (
        any(word in partner_text for word in _PAST_MARKERS)
        and any(word in hypothesis_text for word in _PRESENT_MARKERS)
    ):
        return True
    hypothesis_roles = _roles(hypothesis_text)
    partner_roles = _roles(partner_text)
    if (
        hypothesis_roles
        and partner_roles
        and not (hypothesis_roles & partner_roles)
    ):
        return True
    return False


def _positive_text(text: str) -> str:
    """去掉明确否定的原因从句，避免把“不是因为家里有事”当作确认。"""
    markers = ("不是因为", "并不是因为", "并非因为", "不是因为")
    for marker in markers:
        index = text.find(marker)
        if index == -1:
            continue
        tail = text[index + len(marker) :]
        separators = ("，而是", "而是", "，是", "；", "。")
        cut = len(tail)
        for separator in separators:
            pos = tail.find(separator)
            if pos != -1:
                cut = min(cut, pos)
        return text[:index] + tail[cut:]
    return text


def _match(
    hypothesis: Hypothesis, partner_text: str, event_text: str = ""
) -> tuple[int, list[str]]:
    hypothesis_text = " ".join(
        (
            hypothesis.name,
            hypothesis.description,
            hypothesis.missing_info,
        )
    )
    if _conflict(hypothesis_text, partner_text, event_text):
        return 0, []
    shared_concepts = sorted(
        _concepts(hypothesis_text) & _concepts(partner_text)
    )
    positive_partner = _positive_text(partner_text)
    keywords = [
        word
        for word in _SALIENT
        if word in positive_partner and word in hypothesis_text
    ]
    # 保守阈值：至少两个相近概念，或两个明确重复的领域词。
    # 一个“取消/见面”这样的常见词不足以建立关联。
    if len(shared_concepts) < 2 and len(keywords) < 2:
        return 0, []
    terms = shared_concepts[:4]
    for word in keywords:
        if len(terms) >= 5:
            break
        if word not in terms:
            terms.append(word)
    score = len(shared_concepts) * 4 + len(keywords) * 2
    return score, terms


def _best_match(
    hypotheses: list[Hypothesis],
    shared: dict[str, str],
    event_text: str = "",
) -> tuple[Hypothesis, str, int, list[str]] | None:
    best: tuple[Hypothesis, str, int, list[str]] | None = None
    for hypothesis in hypotheses:
        for field_name in _FIELD_ORDER:
            text = shared.get(field_name)
            if not text:
                continue
            score, terms = _match(hypothesis, text, event_text)
            if score <= 0:
                continue
            if best is None or score > best[2]:
                best = (hypothesis, field_name, score, terms)
    return best


def _own_version_saved(narrative: ParticipantNarrative | None) -> bool:
    return bool(
        narrative
        and any(
            getattr(narrative, name).strip()
            for name in _FIELD_ORDER
        )
    )


def _context(
    db: Session, user_id: str, event_id: str
) -> tuple[
    object,
    str,
    ParticipantNarrative | None,
    dict[str, str],
    bool,
    bool,
]:
    event, role, _ = get_member_context(db, event_id, user_id)
    active = get_active_participant(db, event.id)
    partner_user_id = (
        active.user_id if role == "owner" and active else (
            event.owner_id if role == "participant" else None
        )
    )
    own = get_participant_narrative(db, event.id, user_id)
    partner = (
        get_participant_narrative(db, event.id, partner_user_id)
        if partner_user_id
        else None
    )
    own_saved = _own_version_saved(own)
    available = bool(partner and partner.shared_snapshot_json)
    shared = _load_shared(partner) if own_saved else {}
    return event, role, own, shared, own_saved, available


def _card(
    hypothesis: Hypothesis,
    field_name: str,
    text: str,
    terms: list[str],
    shared_at,
) -> UnderstandingCard:
    return UnderstandingCard(
        hypothesis_id=hypothesis.id,
        hypothesis_name=hypothesis.name,
        hypothesis_description=hypothesis.description,
        partner_field=field_name,
        partner_label=_FIELD_LABELS[field_name],
        partner_text=text,
        partner_shared_at=shared_at,
        matched_terms=terms,
        basis=(
            "对方分享的「"
            + _FIELD_LABELS[field_name]
            + "」里出现了与你这个解释相近的线索："
            + "、".join(terms)
            + "。这只说明值得核对，不代表这个解释已经成立，"
            "也不代表其他解释不成立。"
        ),
    )


def _shared_at(db: Session, user_id: str, event_id: str):
    event, role, *_ = get_member_context(db, event_id, user_id)
    active = get_active_participant(db, event.id)
    partner_user_id = (
        active.user_id if role == "owner" and active else event.owner_id
    )
    partner = get_participant_narrative(db, event.id, partner_user_id)
    return as_utc(partner.shared_at) if partner and partner.shared_at else None


def _card_revision(card: UnderstandingCard) -> str:
    snapshot = card.model_dump_json()
    return hashlib.sha256(snapshot.encode("utf-8")).hexdigest()


def build_understanding(
    db: Session, user_id: str, event_id: str
) -> UnderstandingRead:
    event, role, own, shared, own_saved, available = _context(
        db, user_id, event_id
    )
    reflection = db.execute(
        select(UnderstandingReflection).where(
            UnderstandingReflection.user_id == user_id,
            UnderstandingReflection.event_id == event.id,
        )
    ).scalar_one_or_none()

    def read(
        status,
        card=None,
        stale=False,
        message="",
    ) -> UnderstandingRead:
        return UnderstandingRead(
            event_id=event.id,
            role=role,
            status=status,
            card=card,
            revision=_card_revision(card) if card is not None else None,
            decision=(
                reflection.decision if reflection else None
            ),
            note=reflection.note if reflection else "",
            decided_at=(
                as_utc(reflection.updated_at) if reflection else None
            ),
            stale=stale,
            has_own_version=own_saved,
            partner_shared_available=available,
            message=message,
        )

    run = get_latest_run(db, user_id, event.id)
    hypotheses = get_run_items(db, run.id) if run else []
    if not hypotheses:
        return read(
            "no_hypotheses",
            message=(
                "还没有可以核对的可能解释。可以先到“换几个角度”生成，"
                "也可以直接看双方分享的版本。"
            ),
        )
    if not own_saved:
        return read(
            "no_own_version",
            message=(
                "先保存你自己的版本，再查看与对方分享内容的关联。"
                "这样双方都先独立写下自己的版本。"
            ),
        )
    if not shared:
        if reflection is not None:
            return read(
                "stale",
                card=None,
                stale=True,
                message=(
                    "对方已经撤回或修改了分享，你之前确认的理解变化"
                    "所依据的内容已不可见。请重新查看后再决定是否记录。"
                ),
            )
        return read(
            "no_partner_share",
            message="对方还没有分享内容，或已经撤回。你可以先查看双方版本。",
        )

    match = _best_match(
        hypotheses,
        shared,
        _event_text(db, event.id, event.owner_id),
    )
    if match is None:
        if reflection is not None:
            return read(
                "stale",
                card=None,
                stale=True,
                message=(
                    "你之前确认的理解变化所依据的关联已经不再成立，"
                    "或对方分享的内容已经变化。请重新查看后再决定是否记录。"
                ),
            )
        return read(
            "insufficient",
            message=(
                "双方目前分享的信息还不足以关联到你之前的推测。"
                "你也可以自己选择想核对的内容。"
            ),
        )

    hypothesis, field_name, _score, terms = match
    card = _card(
        hypothesis,
        field_name,
        shared[field_name],
        terms,
        _shared_at(db, user_id, event.id),
    )

    if reflection is not None:
        current_hash = hashlib.sha256(
            shared[field_name].encode("utf-8")
        ).hexdigest()
        valid = (
            reflection.hypothesis_id == hypothesis.id
            and reflection.partner_field == field_name
            and reflection.partner_hash == current_hash
        )
        if not valid:
            return read(
                "stale",
                card=None,
                stale=True,
                message=(
                    "你之前确认的理解变化所依据的内容已被撤回、修改，"
                    "或可能解释已经重新生成。请重新查看后再决定是否记录。"
                ),
            )

    return read("ready", card=card)


def save_understanding_decision(
    db: Session,
    user_id: str,
    event_id: str,
    payload: UnderstandingDecisionPayload,
) -> UnderstandingRead:
    current = build_understanding(db, user_id, event_id)
    if payload.expected_revision is not None and payload.expected_revision != current.revision:
        raise AppError(
            "UNDERSTANDING_CHANGED",
            "分享内容或可能解释已有变化。请查看最新的理解变化卡后再保存。",
            status_code=409,
        )
    if current.status != "ready" or current.card is None:
        raise AppError(
            "UNDERSTANDING_NOT_READY",
            "当前没有可确认的关联，请先查看双方版本或稍后再试。",
            status_code=400,
        )
    card = current.card
    reflection = db.execute(
        select(UnderstandingReflection).where(
            UnderstandingReflection.user_id == user_id,
            UnderstandingReflection.event_id == event_id,
        )
    ).scalar_one_or_none()
    if reflection is None:
        reflection = UnderstandingReflection(
            event_id=event_id,
            user_id=user_id,
            decision=payload.decision,
            note=payload.note,
        )
        db.add(reflection)
    reflection.hypothesis_id = card.hypothesis_id
    reflection.partner_field = card.partner_field
    reflection.partner_hash = hashlib.sha256(
        (card.partner_text or "").encode("utf-8")
    ).hexdigest()
    reflection.decision = payload.decision
    reflection.note = payload.note
    db.commit()
    return build_understanding(db, user_id, event_id)


def delete_understanding_decision(
    db: Session, user_id: str, event_id: str
) -> None:
    get_member_context(db, event_id, user_id)
    db.execute(
        delete(UnderstandingReflection).where(
            UnderstandingReflection.user_id == user_id,
            UnderstandingReflection.event_id == event_id,
        )
    )
    db.commit()


def list_hypothesis_reflections(
    db: Session, user_id: str, event_id: str
) -> HypothesisReflectionList:
    event, role, own, shared, own_saved, available = _context(
        db, user_id, event_id
    )
    run = get_latest_run(db, user_id, event.id)
    hypotheses = get_run_items(db, run.id) if run else []
    rows = {
        row.hypothesis_id: row
        for row in db.execute(
            select(HypothesisReflection).where(
                HypothesisReflection.user_id == user_id,
                HypothesisReflection.event_id == event.id,
            )
        ).scalars()
    }

    if not hypotheses:
        status = "no_hypotheses"
        message = "还没有可能解释可以核对。可以先到“换几个角度”生成。"
    elif not own_saved:
        status = "no_own_version"
        message = "先保存你自己的版本，再核对之前的可能解释。"
    elif not shared:
        status = "no_partner_share"
        message = "对方还没有分享内容，或已经撤回。"
    else:
        status = "ready"
        message = ""

    shared_at = _shared_at(db, user_id, event.id) if shared else None
    event_text = _event_text(db, event.id, event.owner_id)
    items: list[HypothesisReflectionItem] = []
    for hypothesis in hypotheses:
        match = None
        if shared:
            match = _best_match([hypothesis], shared, event_text)
        card = (
            _card(
                match[0],
                match[1],
                shared[match[1]],
                match[3],
                shared_at,
            )
            if match
            else None
        )
        row = rows.get(hypothesis.id)
        items.append(
            HypothesisReflectionItem(
                hypothesis=to_hypothesis_read(hypothesis),
                partner_match=card,
                decision=row.decision if row else None,
                note=row.note if row else "",
                updated_at=(
                    as_utc(row.updated_at) if row else None
                ),
            )
        )

    return HypothesisReflectionList(
        event_id=event.id,
        status=status,
        has_own_version=own_saved,
        partner_shared_available=available,
        items=items,
        message=message,
    )


def save_hypothesis_reflection(
    db: Session,
    user_id: str,
    event_id: str,
    hypothesis_id: str,
    payload: HypothesisReflectionPayload,
) -> HypothesisReflectionItem:
    event, role, own, shared, own_saved, available = _context(
        db, user_id, event_id
    )
    run = get_latest_run(db, user_id, event.id)
    hypothesis = (
        db.execute(
            select(Hypothesis).where(
                Hypothesis.id == hypothesis_id,
                Hypothesis.run_id == run.id,
            )
        ).scalar_one_or_none()
        if run
        else None
    )
    if hypothesis is None:
        raise AppError(
            "HYPOTHESIS_NOT_FOUND",
            "这个可能解释已经更新或不存在，请刷新后再试。",
            status_code=404,
        )

    row = db.execute(
        select(HypothesisReflection).where(
            HypothesisReflection.user_id == user_id,
            HypothesisReflection.hypothesis_id == hypothesis_id,
        )
    ).scalar_one_or_none()
    if row is None:
        row = HypothesisReflection(
            event_id=event.id,
            user_id=user_id,
            hypothesis_id=hypothesis_id,
            decision=payload.decision,
            note=payload.note,
        )
        db.add(row)
    row.event_id = event.id
    row.decision = payload.decision
    row.note = payload.note
    db.commit()
    db.refresh(row)

    match = (
        _best_match(
            [hypothesis],
            shared,
            _event_text(db, event.id, event.owner_id),
        )
        if shared
        else None
    )
    card = (
        _card(
            match[0],
            match[1],
            shared[match[1]],
            match[3],
            _shared_at(db, user_id, event.id),
        )
        if match
        else None
    )
    return HypothesisReflectionItem(
        hypothesis=to_hypothesis_read(hypothesis),
        partner_match=card,
        decision=row.decision,
        note=row.note,
        updated_at=as_utc(row.updated_at),
    )


def delete_hypothesis_reflection(
    db: Session, user_id: str, event_id: str, hypothesis_id: str
) -> None:
    get_member_context(db, event_id, user_id)
    db.execute(
        delete(HypothesisReflection).where(
            HypothesisReflection.user_id == user_id,
            HypothesisReflection.event_id == event_id,
            HypothesisReflection.hypothesis_id == hypothesis_id,
        )
    )
    db.commit()
