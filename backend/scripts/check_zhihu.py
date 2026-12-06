from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# 允许直接运行：python scripts/check_zhihu.py
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Windows 下避免中文输出被按本地代码页编码后显示乱码。
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

from app.core.config import get_settings  # noqa: E402


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="用官方 zhihu_search API 做一次最小真实调用验证。不会输出 Access Secret。"
    )
    parser.add_argument(
        "--query",
        default="如何面对朋友临时取消约定",
        help="用于验证的公开主题关键词，不要填写私人叙述或个人信息。",
    )
    parser.add_argument("--count", type=int, default=3, help="返回数量，1-10。")
    args = parser.parse_args()

    settings = get_settings()
    secret = settings.zhihu_access_secret.strip()
    if not secret:
        print("未配置 ZHIHU_ACCESS_SECRET。")
        print("1. 打开 https://developer.zhihu.com/profile 获取 Access Secret")
        print("2. 在项目根目录 .env 中设置 ZHIHU_ACCESS_SECRET=...")
        print("3. 重新运行本脚本；不要把 Secret 发到聊天、截图或仓库。")
        return 2

    count = max(1, min(args.count, 10))
    if settings.zhihu_mode != "real":
        print(
            f"提示：ZHIHU_MODE={settings.zhihu_mode}；本脚本用于直接验证官方接口，"
            "仍会发起真实请求并消耗额度。"
        )
    params = urllib.parse.urlencode({"Query": args.query, "Count": count})
    url = f"{settings.zhihu_api_base.rstrip('/')}/api/v1/content/zhihu_search?{params}"
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {secret}",
            "X-Request-Timestamp": str(int(time.time())),
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="GET",
    )

    print(f"查询：{args.query}")
    print(f"数量：{count}")
    print("提示：这会消耗当前账号的知乎搜索额度，请勿循环调用。")

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = response.read().decode("utf-8")
            status = response.status
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"HTTP 错误：{exc.code}")
        _print_error(body)
        return 1
    except urllib.error.URLError as exc:
        print(f"网络错误：{exc.reason}")
        return 1

    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        print(f"HTTP {status}，但响应不是 JSON：{body[:300]}")
        return 1

    code = payload.get("Code")
    if code != 0:
        print(f"接口返回 Code={code}")
        _print_error(body)
        return 1

    data = payload.get("Data") or {}
    items = data.get("Items") or []
    print(f"HTTP {status}，Code=0，返回 {len(items)} 条。")
    if not items:
        print(f"无结果。EmptyReason={data.get('EmptyReason', '')}")
        return 0

    for index, item in enumerate(items, start=1):
        print(f"\n[{index}] {item.get('Title', '')}")
        print(f"    作者：{item.get('AuthorName', '')}")
        print(f"    类型：{item.get('ContentType', '')}  赞同：{item.get('VoteUpCount', 0)}")
        print(f"    链接：{item.get('Url', '')}")
        summary = (item.get("ContentText") or "").replace("\n", " ")
        print(f"    摘要：{summary[:120]}")

    print("\n真实验证完成：以上字段来自知乎官方接口。")
    print("请确认返回链接可打开、作者与标题真实；不要用示例数据替代这次验证。")
    return 0


def _print_error(body: str) -> None:
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        print(body[:500])
        return
    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict):
        print(f"错误：{error.get('code', '')} {error.get('message', '')}")
    else:
        print(f"Message：{payload.get('Message', '')}")


if __name__ == "__main__":
    raise SystemExit(main())
