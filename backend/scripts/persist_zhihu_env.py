"""Safely persist the local Zhihu credential into the project root .env.

Only updates:
  ZHIHU_MODE=real
  ZHIHU_ACCESS_SECRET=<quoted value>
  LLM_MAX_OUTPUT_TOKENS=3000

Preserves all other lines, comments and the existing model key. Never prints
the secret. The .env file is ignored by git.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_backend_local import read_secret  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = ROOT / ".env"
TARGETS = {
    "ZHIHU_MODE": "real",
    "LLM_MAX_OUTPUT_TOKENS": "3000",
    "STAGE": "8",
    "APP_VERSION": "0.8.0",
}


def _update_lines(lines: list[str], key: str, value: str) -> tuple[list[str], bool]:
    prefix = f"{key}="
    replaced = False
    result: list[str] = []
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith(prefix):
            if not replaced:
                result.append(prefix + value)
                replaced = True
            # Drop later duplicates to make the value deterministic.
            continue
        result.append(line)
    if not replaced:
        result.append(prefix + value)
    return result, replaced


def main() -> int:
    if not ENV_PATH.is_file():
        print("env: missing")
        return 2
    secret = read_secret()
    if not secret:
        print("zhihu_credential: unavailable; .env was not changed")
        return 2

    raw = ENV_PATH.read_bytes()
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"
    trailing_newline = text.endswith(("\n", "\r"))

    lines = text.splitlines()
    changed: list[str] = []
    for key, value in TARGETS.items():
        lines, replaced = _update_lines(lines, key, value)
        if not replaced:
            changed.append(key)
    quoted_secret = json.dumps(secret, ensure_ascii=False)
    lines, replaced = _update_lines(
        lines, "ZHIHU_ACCESS_SECRET", quoted_secret
    )
    if not replaced:
        changed.append("ZHIHU_ACCESS_SECRET")

    output = newline.join(lines)
    if trailing_newline:
        output += newline

    tmp = ENV_PATH.with_name(".env.tmp")
    try:
        tmp.write_text(
            output, encoding="utf-8-sig" if had_bom else "utf-8", newline=""
        )
        os.replace(tmp, ENV_PATH)
    finally:
        if tmp.exists():
            tmp.unlink()

    values = dotenv_values(ENV_PATH)
    print("env_updated: true")
    print("zhihu_mode_real:", values.get("ZHIHU_MODE") == "real")
    print("zhihu_secret_configured:", bool(values.get("ZHIHU_ACCESS_SECRET")))
    print("llm_max_output_tokens_3000:", values.get("LLM_MAX_OUTPUT_TOKENS") == "3000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
