from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.time import as_utc
from app.db.models import ParticipantNarrative
from app.schemas.diff import (
    DiffFieldComparison,
    DiffObservation,
    DiffRead,
)
from app.services.invites import (
    get_active_participant,
    get_member_context,
    get_participant_narrative,
)

_FIELDS = (
    ("memory", "我记得的经过"),
    ("known_info", "当时我知道的信息"),
    ("feelings", "我的感受"),
    ("hope", "我希望对方了解的内容"),
)
_KEYS = {key for key, _ in _FIELDS}
_LABELS = dict(_FIELDS)


def _load_shared(narrative: ParticipantNarrative | None) -> dict[str, str]:
    if narrative is None or not narrative.shared_snapshot_json:
        return {}
    try:
        raw = json.loads(narrative.shared_snapshot_json)
    except (json.JSONDecodeError, TypeError) as exc:
        raise AppError(
            "SHARED_DATA_INVALID",
            "保存的共享内容无法读取，请让对方重新确认分享范围。",
            status_code=500,
        ) from exc
    if not isinstance(raw, dict):
        raise AppError(
            "SHARED_DATA_INVALID",
            "保存的共享内容格式不正确，请让对方重新确认分享范围。",
            status_code=500,
        )
    return {
        key: str(raw[key])
        for key in _KEYS
        if isinstance(raw.get(key), str) and raw[key].strip()
    }


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _shared_state(a: str | None, b: str | None) -> str:
    if a and b:
        return "both"
    if a:
        return "owner_only"
    if b:
        return "participant_only"
    return "neither"


def build_diff(db: Session, user_id: str, event_id: str) -> DiffRead:
    event, role, _ = get_member_context(db, event_id, user_id)
    active = get_active_participant(db, event.id)
    participant_user_id = active.user_id if active else None

    owner_narrative = get_participant_narrative(
        db, event.id, event.owner_id
    )
    participant_narrative = (
        get_participant_narrative(db, event.id, participant_user_id)
        if participant_user_id
        else None
    )
    owner_shared = _load_shared(owner_narrative)
    participant_shared = _load_shared(participant_narrative)
    me_narrative = (
        owner_narrative if role == "owner" else participant_narrative
    )
    has_own_version = bool(
        me_narrative
        and any(
            getattr(me_narrative, name).strip()
            for name in _KEYS
        )
    )
    partner_narrative = (
        participant_narrative if role == "owner" else owner_narrative
    )
    partner_available = bool(
        partner_narrative and partner_narrative.shared_snapshot_json
    )
    partner_content_locked = partner_available and not has_own_version
    if not has_own_version:
        if role == "owner":
            participant_shared = {}
        else:
            owner_shared = {}

    fields: list[DiffFieldComparison] = []
    observations: list[DiffObservation] = []
    questions: list[str] = []

    owner_count = len(owner_shared)
    participant_count = len(participant_shared)
    if owner_count and participant_count:
        status = "ready"
    elif owner_count or participant_count:
        status = "partial"
    else:
        status = "no_shared"

    if status == "no_shared":
        observations.append(
            DiffObservation(
                kind="insufficient",
                title="双方尚未分享任何内容",
                description=(
                    "目前没有可用于对照的授权内容。等双方各自选择并确认分享后，"
                    "这里才会显示对照结果。"
                ),
            )
        )

    for key, label in _FIELDS:
        a = owner_shared.get(key)
        b = participant_shared.get(key)
        state = _shared_state(a, b)
        exact_same = (
            _normalize(a) == _normalize(b) if state == "both" else None
        )
        fields.append(
            DiffFieldComparison(
                key=key,
                label=label,
                owner_text=a,
                participant_text=b,
                state=state,
                exact_same=exact_same,
            )
        )

        if state == "both":
            observations.append(
                DiffObservation(
                    kind="both_shared",
                    title=f"双方都分享了「{label}」",
                    description=(
                        "两份内容都来自双方明确授权的分享快照。"
                        "系统不判断哪一份更准确。"
                    ),
                )
            )
            if exact_same is False:
                if key == "feelings":
                    observations.append(
                        DiffObservation(
                            kind="feeling_difference",
                            title="双方对感受的表达不同",
                            description=(
                                "感受可以不同，不需要统一或被纠正。"
                                "这里只呈现双方各自愿意分享的表述。"
                            ),
                        )
                    )
                else:
                    observations.append(
                        DiffObservation(
                            kind="different_wording",
                            title=f"「{label}」的表述不同（仅文字层面）",
                            description=(
                                "这只说明双方愿意分享的表述不完全相同，"
                                "不等同于事实冲突，也不说明谁更准确。"
                                "系统暂不能判断是否存在实质矛盾；是否核对由双方自行决定。"
                            ),
                        )
                    )
        elif state == "owner_only":
            observations.append(
                DiffObservation(
                    kind="one_sided",
                    title=f"只有发起人分享了「{label}」",
                    description=(
                        "参与者尚未分享这一栏，不等于否认，也不等于事情没有发生。"
                    ),
                )
            )
            questions.append(
                f"关于「{label}」，参与者是否愿意补充自己记得或愿意分享的部分？"
            )
        elif state == "participant_only":
            observations.append(
                DiffObservation(
                    kind="one_sided",
                    title=f"只有参与者分享了「{label}」",
                    description=(
                        "发起人尚未分享这一栏，不等于否认，也不等于事情没有发生。"
                    ),
                )
            )
            questions.append(
                f"关于「{label}」，发起人是否愿意补充自己记得或愿意分享的部分？"
            )
        else:
            observations.append(
                DiffObservation(
                    kind="insufficient",
                    title=f"双方都还没有分享「{label}」",
                    description="当前信息不足，无法对照这一栏。",
                )
            )
            questions.append(
                f"关于「{label}」，双方是否愿意补充？如果不想分享，也可以跳过。"
            )

    if owner_shared.get("memory") and participant_shared.get("memory"):
        if _normalize(owner_shared["memory"]) != _normalize(
            participant_shared["memory"]
        ):
            questions.append(
                "有哪些具体时间、地点、原话或可核对的信息，是双方愿意一起确认的？"
            )
    if owner_shared.get("feelings") and participant_shared.get("feelings"):
        questions.append(
            "你希望对方如何理解你的感受？哪些回应会让你觉得被听见？"
        )
    questions.append(
        "如果暂时不想讨论，也可以先停在这里；不需要当场得出结论或达成一致。"
    )
    questions = list(dict.fromkeys(questions))

    if partner_content_locked:
        questions.append(
            "先保存你自己的版本，再查看对方分享的内容；双方都先独立写下自己的版本。"
        )

    return DiffRead(
        event_id=event.id,
        event_title=event.title,
        demo_case=event.demo_case,
        role=role,
        status=status,
        disclaimer=(
            "这是基于双方明确分享字段的规则对照，不是 AI 判断。"
            "系统不判断谁对谁错，也不把“没有提到”解释为否认。"
        ),
        fields=fields,
        observations=observations,
        open_questions=questions,
        owner_shared_at=(
            as_utc(owner_narrative.shared_at)
            if owner_narrative and owner_narrative.shared_at
            else None
        ),
        participant_shared_at=(
            as_utc(participant_narrative.shared_at)
            if participant_narrative and participant_narrative.shared_at
            else None
        ),
        has_own_version=has_own_version,
        partner_shared_available=partner_available,
        partner_content_locked=partner_content_locked,
    )
