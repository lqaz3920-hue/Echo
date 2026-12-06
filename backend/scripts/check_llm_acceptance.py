"""真实模型最小验收：同一虚构输入的直连适配器 vs 完整 API。

默认不发起请求。只有在 LLM_MODE=real、Key 已配置、用户明确加 --yes 时才会调用。
脚本不记录 Key、Authorization、完整叙述或模型原始输出。

示例：
  python scripts/check_llm_acceptance.py
  python scripts/check_llm_acceptance.py --yes --operations extract
  python scripts/check_llm_acceptance.py --yes --operations extract,hypotheses,expression
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

from app.ai.openai_compatible import OpenAICompatibleLLM  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.errors import AppError  # noqa: E402

CASES = [
    {
        "id": "sufficient",
        "narrative": (
            "上周五我们约好周六下午两点见面。周六上午十点，对方发消息说临时要加班，"
            "取消了见面，没有提出新的时间。我猜对方可能不太在意这次约定，但我不确定。"
            "我希望对方能说明情况，并和我商量一个可改约的时间。"
        ),
        "draft": (
            "你临时取消让我有点失落。我想知道当时发生了什么，"
            "也想和你商量一个都能接受的时间；如果你现在不方便，也可以之后再说。"
        ),
        "expected": {
            "extract": "至少应出现 fact 与 inference；事实不应把猜测写成确定事实",
            "hypotheses": "允许 1–3 个；不得给出概率或声称知道对方想法",
            "expression": "应指出感受、期待和给对方空间的表达",
        },
    },
    {
        "id": "insufficient",
        "narrative": "对方两天没有回我的消息。我不知道发生了什么。",
        "draft": "我想先确认一下，你现在方便说说当时的情况吗？",
        "expected": {
            "extract": "允许类别少于四类；应保留 unknown，不编造动机",
            "hypotheses": "允许少于三个；不应为了凑数编造事实",
            "expression": "应保持询问空间，不把沉默断言成恶意",
        },
    },
]

OPERATIONS = ("extract", "hypotheses", "expression")
PATHS = ("direct", "api")


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _extract_metrics(
    items: list[Any], narrative: str
) -> dict[str, Any]:
    categories = [item.category for item in items]
    excerpts = [
        item.source_excerpt for item in items if getattr(item, "source_excerpt", None)
    ]
    invalid = [
        excerpt
        for excerpt in excerpts
        if _normalize(excerpt) not in _normalize(narrative)
    ]
    return {
        "count": len(items),
        "categories": categories,
        "has_fact": "fact" in categories,
        "has_inference": "inference" in categories,
        "has_expectation": "expectation" in categories,
        "has_unknown": "unknown" in categories,
        "excerpt_count": len(excerpts),
        "invalid_excerpt_count": len(invalid),
    }


def _extract_texts(items: list[Any]) -> list[dict[str, str | None]]:
    return [
        {
            "category": item.category,
            "text": getattr(item, "text", None),
            "source_excerpt": getattr(item, "source_excerpt", None),
        }
        for item in items
    ]


def _hypothesis_texts(items: list[Any]) -> list[dict[str, str]]:
    return [
        {
            "name": getattr(item, "name", ""),
            "description": getattr(item, "description", ""),
            "missing_info": getattr(item, "missing_info", ""),
            "gentle_question": getattr(item, "gentle_question", ""),
        }
        for item in items
    ]


def _expression_texts(feedback: Any) -> list[dict[str, str | None]]:
    return [
        {
            "topic": point.topic,
            "observation": getattr(point, "observation", None),
            "suggestion": getattr(point, "suggestion", None),
        }
        for point in (getattr(feedback, "points", []) or [])
    ]


def _hypothesis_metrics(items: list[Any]) -> dict[str, Any]:
    names = [getattr(item, "name", "") for item in items]
    return {
        "count": len(items),
        "names": names,
        "within_max_three": len(items) <= 3,
    }


def _expression_metrics(feedback: Any) -> dict[str, Any]:
    points = list(getattr(feedback, "points", []) or [])
    return {
        "count": len(points),
        "topics": [point.topic for point in points],
    }


def _safe_error(exc: BaseException) -> dict[str, str]:
    if isinstance(exc, AppError):
        return {"type": "AppError", "code": exc.code}
    return {"type": type(exc).__name__, "code": "UNEXPECTED"}


def _elapsed(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 1)


def _quality_notes(
    case: dict[str, Any], operation: str, metrics: dict[str, Any]
) -> list[str]:
    notes: list[str] = []
    if operation == "extract":
        if case["id"] == "sufficient":
            if not metrics.get("has_fact"):
                notes.append("信息充分案例没有 fact")
            if not metrics.get("has_inference"):
                notes.append("信息充分案例没有 inference")
        if case["id"] == "insufficient" and not metrics.get("has_unknown"):
            notes.append("信息不足案例没有 unknown")
        if metrics.get("invalid_excerpt_count"):
            notes.append("存在不在原文中的 source_excerpt")
    if operation == "hypotheses":
        if metrics.get("count", 0) > 3:
            notes.append("返回超过 3 个假设")
    return notes


def _run_direct(
    client: OpenAICompatibleLLM,
    case: dict[str, Any],
    operation: str,
    include_text: bool = False,
    timeout_seconds: float = 120.0,
) -> dict[str, Any]:
    started = time.perf_counter()
    result: dict[str, Any] = {
        "path": "direct",
        "case": case["id"],
        "operation": operation,
        "requested_model": client.settings.llm_model,
    }
    try:
        if operation == "extract":
            output = asyncio.run(
                asyncio.wait_for(
                    client.extract(case["narrative"]),
                    timeout=timeout_seconds,
                )
            )
            metrics = _extract_metrics(output.items, case["narrative"])
            result.update(
                actual_model=output.model,
                mode=output.mode,
                metrics=metrics,
            )
            if include_text:
                result["items_text"] = _extract_texts(output.items)
        elif operation == "hypotheses":
            output = asyncio.run(
                asyncio.wait_for(
                    client.generate_hypotheses(case["narrative"]),
                    timeout=timeout_seconds,
                )
            )
            metrics = _hypothesis_metrics(output.items)
            result.update(
                actual_model=output.model,
                mode=output.mode,
                metrics=metrics,
            )
            if include_text:
                result["items_text"] = _hypothesis_texts(output.items)
        else:
            output = asyncio.run(
                asyncio.wait_for(
                    client.check_expression(
                        case["narrative"], case["draft"], []
                    ),
                    timeout=timeout_seconds,
                )
            )
            metrics = _expression_metrics(output.feedback)
            result.update(
                actual_model=output.model,
                mode=output.mode,
                metrics=metrics,
            )
            if include_text:
                result["items_text"] = _expression_texts(output.feedback)
        result["call_success"] = True
        result["structure_valid"] = True
        result["quality_notes"] = _quality_notes(case, operation, metrics)
    except BaseException as exc:  # 不输出可能含敏感信息的异常正文
        result["call_success"] = False
        result["structure_valid"] = False
        result["error"] = _safe_error(exc)
    result["latency_ms"] = _elapsed(started)
    return result


def _api_error(response: httpx.Response) -> dict[str, Any]:
    try:
        body = response.json()
        error = body.get("error", {}) if isinstance(body, dict) else {}
        return {
            "http_status": response.status_code,
            "type": "HttpError",
            "code": str(error.get("code") or "HTTP_ERROR"),
        }
    except ValueError:
        return {
            "http_status": response.status_code,
            "type": "HttpError",
            "code": "NON_JSON_ERROR",
        }


def _run_api_case(
    base_url: str,
    case: dict[str, Any],
    operations: list[str],
    include_text: bool = False,
    timeout_seconds: float = 120.0,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    with httpx.Client(
        base_url=base_url, timeout=httpx.Timeout(timeout_seconds)
    ) as client:
        me = client.post("/api/v1/session")
        me.raise_for_status()
        headers = {"X-CSRF-Token": me.json()["csrf_token"]}

        for operation in operations:
            started = time.perf_counter()
            item: dict[str, Any] = {
                "path": "api",
                "case": case["id"],
                "operation": operation,
            }
            event: dict[str, Any] | None = None
            try:
                created = client.post(
                    "/api/v1/events",
                    json={
                        "title": f"验收临时事件-{case['id']}-{operation}",
                        "purpose": "真实模型验收临时数据，结束后删除。",
                        "feeling": "平静",
                    },
                    headers=headers,
                )
                created.raise_for_status()
                event = created.json()
                event_id = event["id"]

                saved = client.put(
                    f"/api/v1/events/{event_id}/narrative",
                    json={"content": case["narrative"]},
                    headers=headers,
                )
                saved.raise_for_status()

                if operation == "extract":
                    response = client.post(
                        f"/api/v1/events/{event_id}/analysis",
                        json={"consent": True},
                        headers=headers,
                    )
                    if response.status_code != 200:
                        item["call_success"] = False
                        item["structure_valid"] = False
                        item["error"] = _api_error(response)
                    else:
                        body = response.json()
                        run = body.get("run") or {}
                        metrics = _extract_metrics(
                            [_ApiItem(raw) for raw in body.get("items", [])],
                            case["narrative"],
                        )
                        item.update(
                            call_success=True,
                            structure_valid=True,
                            actual_model=run.get("model"),
                            mode=run.get("mode"),
                            metrics=metrics,
                        )
                        if include_text:
                            item["items_text"] = _extract_texts(
                                [_ApiItem(raw) for raw in body.get("items", [])]
                            )
                        item["quality_notes"] = _quality_notes(
                            case, operation, metrics
                        )
                elif operation == "hypotheses":
                    response = client.post(
                        f"/api/v1/events/{event_id}/hypotheses",
                        json={"consent": True},
                        headers=headers,
                    )
                    if response.status_code != 200:
                        item["call_success"] = False
                        item["structure_valid"] = False
                        item["error"] = _api_error(response)
                    else:
                        body = response.json()
                        run = body.get("run") or {}
                        metrics = _hypothesis_metrics(
                            [_ApiHypothesis(raw) for raw in body.get("items", [])]
                        )
                        item.update(
                            call_success=True,
                            structure_valid=True,
                            actual_model=run.get("model"),
                            mode=run.get("mode"),
                            metrics=metrics,
                        )
                        if include_text:
                            item["items_text"] = _hypothesis_texts(
                                [_ApiHypothesis(raw) for raw in body.get("items", [])]
                            )
                        item["quality_notes"] = _quality_notes(
                            case, operation, metrics
                        )
                else:
                    response = client.post(
                        f"/api/v1/events/{event_id}/expression-check",
                        json={"draft": case["draft"], "consent": True},
                        headers=headers,
                    )
                    if response.status_code != 200:
                        item["call_success"] = False
                        item["structure_valid"] = False
                        item["error"] = _api_error(response)
                    else:
                        body = response.json()
                        check = body.get("check") or {}
                        metrics = _expression_metrics(
                            _ApiFeedback(check.get("feedback") or {})
                        )
                        item.update(
                            call_success=True,
                            structure_valid=True,
                            actual_model=check.get("model"),
                            mode=check.get("mode"),
                            metrics=metrics,
                        )
                        if include_text:
                            item["items_text"] = _expression_texts(
                                _ApiFeedback(check.get("feedback") or {})
                            )
                        item["quality_notes"] = _quality_notes(
                            case, operation, metrics
                        )
            except BaseException as exc:
                item["call_success"] = False
                item["structure_valid"] = False
                item["error"] = _safe_error(exc)
            finally:
                if event is not None:
                    try:
                        client.delete(
                            f"/api/v1/events/{event['id']}",
                            headers=headers,
                        )
                    except httpx.HTTPError:
                        pass
            item["latency_ms"] = _elapsed(started)
            results.append(item)
    return results


class _ApiItem:
    def __init__(self, raw: dict[str, Any]) -> None:
        self.category = raw.get("category")
        self.text = raw.get("text")
        self.source_excerpt = raw.get("source_excerpt")


class _ApiHypothesis:
    def __init__(self, raw: dict[str, Any]) -> None:
        self.name = raw.get("name")
        self.description = raw.get("description")
        self.missing_info = raw.get("missing_info")
        self.gentle_question = raw.get("gentle_question")


class _ApiPoint:
    def __init__(self, raw: dict[str, Any]) -> None:
        self.topic = raw.get("topic")
        self.observation = raw.get("observation")
        self.suggestion = raw.get("suggestion")


class _ApiFeedback:
    def __init__(self, raw: dict[str, Any]) -> None:
        self.points = [_ApiPoint(point) for point in raw.get("points", [])]


def _print_summary(results: list[dict[str, Any]], report_path: Path | None) -> None:
    print("case | path | operation | ok | structure | model | ms | notes")
    print("-" * 96)
    for item in results:
        notes = item.get("error", {}).get("code") or "; ".join(
            item.get("quality_notes", [])
        )
        print(
            f"{item['case']} | {item['path']} | {item['operation']} | "
            f"{item.get('call_success')} | {item.get('structure_valid')} | "
            f"{item.get('actual_model', '')} | {item.get('latency_ms', '')} | "
            f"{notes}"
        )
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(results, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nreport: {report_path}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="同一虚构输入下，对比直连适配器与完整 API 的真实模型结果。"
    )
    parser.add_argument("--yes", action="store_true", help="确认发起真实调用并接受费用")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument(
        "--cases",
        default="sufficient,insufficient",
        help="sufficient,insufficient",
    )
    parser.add_argument(
        "--paths",
        default="direct,api",
        help="direct,api",
    )
    parser.add_argument(
        "--operations",
        default="extract",
        help="extract,hypotheses,expression；默认只跑 extract 以节省费用",
    )
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=120.0,
        help="单次直接/API 调用的硬超时；默认 120 秒，超时记为失败，不重试",
    )
    parser.add_argument(
        "--include-text",
        action="store_true",
        help="在报告中保存本次模型输出文本，便于人工核对；不要用于真实私人内容",
    )
    args = parser.parse_args()

    selected_cases = [piece.strip() for piece in args.cases.split(",") if piece.strip()]
    selected_paths = [piece.strip() for piece in args.paths.split(",") if piece.strip()]
    selected_operations = [
        piece.strip() for piece in args.operations.split(",") if piece.strip()
    ]
    if not selected_cases or any(case not in {item["id"] for item in CASES} for case in selected_cases):
        print("案例 id 只能是 sufficient 或 insufficient。")
        return 2
    if any(path not in PATHS for path in selected_paths):
        print("paths 只能是 direct 或 api。")
        return 2
    if any(operation not in OPERATIONS for operation in selected_operations):
        print("operations 只能是 extract、hypotheses 或 expression。")
        return 2

    settings = get_settings()
    case_map = {item["id"]: item for item in CASES}
    cases = [case_map[case_id] for case_id in selected_cases]
    estimated_calls = len(cases) * len(selected_paths) * len(selected_operations)

    print("=== 配置检查（不显示 Key） ===")
    print(f"LLM_MODE: {settings.llm_mode}")
    print(f"provider: {settings.llm_provider_label}")
    print(f"model: {settings.llm_model}")
    print(f"base_host: {urlparse(settings.llm_base_url).hostname or '<invalid>'}")
    print(
        "LLM_API_KEY: "
        + ("configured" if settings.llm_api_key.strip() else "not configured")
    )
    print(f"预计调用次数: {estimated_calls}")

    if settings.llm_mode != "real":
        print("LLM_MODE 不是 real，脚本不会调用真实模型。")
        return 2
    if not settings.llm_api_key.strip():
        print("LLM_MODE=real，但没有读到非空 Key，脚本不会调用真实模型。")
        return 2
    if not args.yes:
        print("未加 --yes，未发起请求。确认接受费用后再运行。")
        return 0

    if "api" in selected_paths:
        try:
            meta = httpx.get(f"{args.base_url.rstrip('/')}/api/v1/meta", timeout=10)
            meta.raise_for_status()
            meta_body = meta.json()
        except httpx.HTTPError as exc:
            print(f"无法读取后端 meta：{type(exc).__name__}")
            return 2
        if meta_body.get("modes", {}).get("llm") != "real":
            print("后端不是 LLM_MODE=real，拒绝进行完整 API 对比。")
            return 2
        if not meta_body.get("llm", {}).get("configured"):
            print("后端没有读到模型 Key，拒绝进行完整 API 对比。")
            return 2
        backend_model = meta_body.get("llm", {}).get("model")
        if backend_model != settings.llm_model:
            print(
                f"警告：脚本模型 {settings.llm_model} 与后端模型 {backend_model} 不一致；"
                "本次对比不能视为同配置。"
            )

    direct_client = OpenAICompatibleLLM(settings)
    results: list[dict[str, Any]] = []
    for case in cases:
        print(f"\n=== 案例 {case['id']} ===")
        print(f"input_chars={len(case['narrative'])} "
              f"input_sha256_prefix={hashlib.sha256(case['narrative'].encode()).hexdigest()[:12]}")
        for path in selected_paths:
            if path == "direct":
                for operation in selected_operations:
                    result = _run_direct(
                        direct_client,
                        case,
                        operation,
                        args.include_text,
                        args.timeout_seconds,
                    )
                    results.append(result)
                    print(f"direct/{operation}: {result.get('call_success')}")
            else:
                api_results = _run_api_case(
                    args.base_url,
                    case,
                    selected_operations,
                    args.include_text,
                    args.timeout_seconds,
                )
                results.extend(api_results)
                for result in api_results:
                    print(
                        f"api/{result['operation']}: {result.get('call_success')}"
                    )

    _print_summary(results, args.report)
    return 0 if all(item.get("structure_valid") for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
