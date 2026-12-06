"""Start the local backend, optionally injecting the Zhihu secret from Windows Credential Manager.

This is a local-development convenience only. It never prints or writes the secret.
It does not read `.env`; the backend may still load non-secret `.env` settings.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path
from ctypes import wintypes

from dotenv import dotenv_values

TARGET = "zhihu-cli:access-secret"
CRED_TYPE_GENERIC = 1
BACKEND = Path(__file__).resolve().parents[1]
PYTHON = BACKEND / ".venv" / "Scripts" / "python.exe"


class Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.c_void_p),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def read_secret() -> str | None:
    if os.name != "nt":
        return None
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    advapi32.CredReadW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(ctypes.POINTER(Credential)),
    ]
    advapi32.CredReadW.restype = wintypes.BOOL
    advapi32.CredFree.argtypes = [ctypes.c_void_p]
    advapi32.CredFree.restype = None
    credential = ctypes.POINTER(Credential)()
    if not advapi32.CredReadW(
        TARGET, CRED_TYPE_GENERIC, 0, ctypes.byref(credential)
    ):
        return None
    try:
        size = credential.contents.CredentialBlobSize
        raw = ctypes.string_at(credential.contents.CredentialBlob, size)
    finally:
        advapi32.CredFree(credential)
    for encoding in ("utf-8", "utf-16-le"):
        try:
            text = raw.decode(encoding).rstrip("\x00")
        except UnicodeDecodeError:
            continue
        if text.strip():
            return text
    return None


def main() -> int:
    env = os.environ.copy()
    secret = read_secret()
    env_file = BACKEND.parent / ".env"
    file_values = dotenv_values(env_file) if env_file.is_file() else {}
    if secret:
        env["ZHIHU_ACCESS_SECRET"] = secret
        env["ZHIHU_MODE"] = "real"
        print("zhihu_credential: loaded from Windows Credential Manager")
    else:
        # Do not force Mock: an existing .env may already contain a real secret.
        effective_mode = (
            env.get("ZHIHU_MODE")
            or file_values.get("ZHIHU_MODE")
            or "mock"
        )
        effective_secret = bool(
            env.get("ZHIHU_ACCESS_SECRET")
            or file_values.get("ZHIHU_ACCESS_SECRET")
        )
        print(
            "zhihu_credential: not in Windows Credential Manager; "
            f"using ZHIHU_MODE={effective_mode}, configured={effective_secret}. "
            "Run scripts/zhihu-auth.ps1 or use developer center if needed."
        )
    # Environment values take precedence over .env; this prevents a stale local
    # 1800-token setting from silently truncating expression feedback.
    env.setdefault("LLM_MAX_OUTPUT_TOKENS", "3000")
    env.setdefault("STAGE", "8")
    env.setdefault("APP_VERSION", "0.8.0")

    command = [
        str(PYTHON),
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
    ]
    return subprocess.call(command, cwd=str(BACKEND), env=env)


if __name__ == "__main__":
    raise SystemExit(main())
