from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.services.analysis import get_latest_run, get_run_items

_CATEGORY_ORDER = ("fact", "inference", "expectation", "unknown")
_CATEGORY_LABEL = {
    "fact": "用户所述的事实",
    "inference": "用户的推测",
    "expectation": "用户的期待",
    "unknown": "用户标记的未知",
}


@dataclass(frozen=True)
class AnalysisContext:
    run_id: str
    fingerprint: str
    text: str
    item_count: int


def build_analysis_context(
    db: Session, user_id: str, event_id: str
) -> AnalysisContext | None:
    """构造阶段 3 当前保留的四类整理上下文。

    只读取最新分析批次中仍然存在的条目；“事实”表示用户当前保留的陈述，
    不是经过独立核实的客观真相。
    """
    run = get_latest_run(db, user_id, event_id)
    if run is None:
        return None
    items = get_run_items(db, run.id)
    if not items:
        return None

    fingerprint_payload = [
        {
            "id": item.id,
            "category": item.category,
            "text": item.text,
            "user_edited": bool(item.user_edited),
            "order_index": item.order_index,
        }
        for item in items
    ]
    fingerprint = hashlib.sha256(
        (
            run.id
            + "|"
            + json.dumps(
                fingerprint_payload, ensure_ascii=False, sort_keys=True
            )
        ).encode("utf-8")
    ).hexdigest()

    sections: list[str] = [
        "以下是用户当前保留的四类整理。",
        "“用户所述的事实”是用户自己确认或编辑的陈述，"
        "不是经过系统独立核实的客观真相。",
    ]
    for category in _CATEGORY_ORDER:
        category_items = [
            item for item in items if item.category == category
        ]
        if not category_items:
            continue
        sections.append(f"\n【{_CATEGORY_LABEL[category]}】")
        sections.extend(f"- {item.text}" for item in category_items)

    return AnalysisContext(
        run_id=run.id,
        fingerprint=fingerprint,
        text="\n".join(sections),
        item_count=len(items),
    )
