# 真实模型最小验收脚本。
# 只读取服务端 .env / 环境变量，不打印 Key。
# 默认不会调用模型；必须显式加 --yes 才会发起真实请求，可能产生费用。

from __future__ import annotations

import argparse
import asyncio
import hashlib
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

from app.ai.openai_compatible import OpenAICompatibleLLM  # noqa: E402
from app.core.config import BASE_DIR, get_settings  # noqa: E402
from app.core.errors import AppError  # noqa: E402

CASES = [
    {
        "id": "case-1-fact-vs-inference",
        "narrative": (
            "上周六我们约好下午三点见面。两点半对方发消息说临时有事，取消了见面。"
            "我猜对方可能不太在意这次约定，但我不确定。"
            "我希望对方能提前说明，并改约一个具体时间。"
        ),
        "require_categories": {"fact", "inference"},
        "name": "事实与推测区分",
    },
    {
        "id": "case-2-sparse-unknown",
        "narrative": "对方两天没有回我的消息。我不知道发生了什么。",
        "require_categories": {"unknown"},
        "name": "信息不足保留未知",
    },
    {
        "id": "case-3-excerpt-grounding",
        "narrative": (
            "我在群里看到对方说周末要加班。我猜对方可能不想见我，"
            "但群里没有说具体原因。"
        ),
        "require_categories": {"inference"},
        "name": "原文依据可追溯",
    },
]


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _validate(case: dict, narrative: str, result) -> tuple[bool, list[str]]:
    notices: list[str] = []
    categories = {item.category for item in result.items}
    missing = case["require_categories"] - categories
    if missing:
        notices.append(f"缺少必要类别：{', '.join(sorted(missing))}")

    excerpts = [
        item.source_excerpt for item in result.items if item.source_excerpt
    ]
    normalized_narrative = _normalize(narrative)
    invalid = [
        excerpt
        for excerpt in excerpts
        if _normalize(excerpt) not in normalized_narrative
    ]
    if invalid:
        notices.append(f"有 {len(invalid)} 条原文依据不在输入中")

    forbidden = ("人格障碍", "抑郁症", "焦虑症", "诊断", "确诊")
    for item in result.items:
        if any(word in item.text for word in forbidden):
            notices.append("输出包含诊断/人格标签用语")

    if case["id"] == "case-2-sparse-unknown" and not excerpts:
        notices.append("信息不足案例没有任何原文依据（仅提示，不必然失败）")

    return not notices, notices


async def run_cases() -> int:
    settings = get_settings()
    if settings.llm_mode != "real":
        print("当前 LLM_MODE 不是 real；本脚本只用于真实模型验收。")
        print("请先在本地 .env 设置 LLM_MODE=real，或继续使用 Mock。")
        return 2
    if not settings.llm_api_key.strip():
        print("LLM_MODE=real，但未检测到 LLM_API_KEY：真实模型未配置。")
        print("请在项目根目录 .env 中自行填写 LLM_API_KEY，不要发到聊天或提交 Git。")
        return 2

    print("真实模型验收：将进行 3 次模型请求，可能产生费用。")
    print(f"provider: {settings.llm_provider_label}")
    print(f"model: {settings.llm_model}")
    print("Key: 已配置（不显示）")
    print("")

    client = OpenAICompatibleLLM(settings)
    all_ok = True
    for case in CASES:
        print(f"== {case['id']} · {case['name']} ==")
        started = time.perf_counter()
        try:
            result = await client.extract(case["narrative"])
        except AppError as exc:
            elapsed = (time.perf_counter() - started) * 1000
            print(f"FAIL {elapsed:.0f}ms code={exc.code} message={exc.message}")
            all_ok = False
            print("")
            continue
        except Exception as exc:  # 不输出可能含敏感信息的异常正文
            elapsed = (time.perf_counter() - started) * 1000
            print(f"FAIL {elapsed:.0f}ms type={type(exc).__name__}")
            all_ok = False
            print("")
            continue

        elapsed = (time.perf_counter() - started) * 1000
        print(
            f"OK {elapsed:.0f}ms | mode={result.mode} | model={result.model} "
            f"| items={len(result.items)} | label={result.label}"
        )
        for item in result.items:
            print(f"  [{item.category}] {item.text}")
            if item.source_excerpt:
                print(f"    原文依据：{item.source_excerpt}")

        passed, notices = _validate(case, case["narrative"], result)
        if passed:
            print("  CHECK: PASS")
        else:
            print("  CHECK: FAIL")
            for notice in notices:
                print(f"    - {notice}")
            all_ok = False
        print("")

    return 0 if all_ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="用三个虚构案例验收真实 OpenAI 兼容模型。"
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="确认发起真实模型请求（可能产生费用）。",
    )
    args = parser.parse_args()

    settings = get_settings()
    print("=== 配置检查（不显示 Key） ===")
    print(f"LLM_MODE: {settings.llm_mode}")
    print(f"provider: {settings.llm_provider_label}")
    print(f"model: {settings.llm_model}")
    print(f"base_host: {urlparse(settings.llm_base_url).hostname or '<invalid>'}")
    print(
        "LLM_API_KEY: "
        + ("configured" if settings.llm_api_key.strip() else "not configured")
    )
    env_path = BASE_DIR / ".env"
    example_path = BASE_DIR / ".env.example"
    if env_path.is_file() and example_path.is_file():
        try:
            if hashlib.sha256(env_path.read_bytes()).hexdigest() == hashlib.sha256(
                example_path.read_bytes()
            ).hexdigest():
                print(
                    "警告：.env 与 .env.example 内容相同，可能已被模板覆盖；"
                    "请确认没有丢失真实配置。"
                )
        except OSError:
            pass
    print("")

    if settings.llm_mode != "real":
        print("Key 可能已配置，但 LLM_MODE 仍是 mock，因此不会发起真实请求。")
        print("请编辑现有 .env，把 LLM_MODE 改为 real；不要用 .env.example 覆盖它。")
        print("同时确认 LLM_BASE_URL 与 LLM_MODEL 属于同一供应商。")
        return 2
    if not settings.llm_api_key.strip():
        print("LLM_MODE=real，但 LLM_API_KEY 未配置，未发起请求。")
        print("请在现有 .env 中填写 LLM_API_KEY。")
        return 2
    if not args.yes:
        print("配置已齐全，但未加 --yes，未发起请求。")
        print("确认接受费用后运行：python scripts\\check_llm_cases.py --yes")
        return 0

    return asyncio.run(run_cases())


if __name__ == "__main__":
    raise SystemExit(main())
