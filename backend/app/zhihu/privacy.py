from __future__ import annotations

import re

from app.zhihu.schemas import ZhihuScrubResponse

_PATTERNS = [
    ("链接", re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)),
    ("邮箱", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("身份证号", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("账号名", re.compile(r"@[A-Za-z0-9_]{2,}")),
]


def scrub_query(query: str) -> ZhihuScrubResponse:
    scrubbed = query
    removed: list[str] = []
    for label, pattern in _PATTERNS:
        if pattern.search(scrubbed):
            scrubbed = pattern.sub(" ", scrubbed)
            removed.append(label)

    scrubbed = " ".join(scrubbed.split()).strip()
    warnings = [
        "自动脱敏只覆盖部分常见格式，请自行检查姓名、学校、单位、地址等识别信息。",
        "请只使用公开主题关键词，不要输入姓名、学校、单位、联系方式或其他个人信息。",
    ]
    if removed:
        warnings.insert(0, f"已移除可能的{'、'.join(removed)}。")
    if not scrubbed:
        warnings.insert(0, "清理后关键词为空，请补充公开主题词。")

    return ZhihuScrubResponse(
        scrubbed_query=scrubbed,
        changed=scrubbed != " ".join(query.split()).strip(),
        removed=removed,
        warnings=warnings,
    )
