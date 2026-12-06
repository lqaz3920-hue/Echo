from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Request, Response

from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import AuthSession, User

logger = logging.getLogger(__name__)

# 开发环境未配置 SESSION_SECRET 时的进程内临时密钥。
# 生产环境会在 Settings 校验阶段强制要求显式配置，不会使用此值。
_FALLBACK_SESSION_SECRET = secrets.token_urlsafe(48)
_fallback_warned = False


def get_session_secret(settings: Settings) -> str:
    global _fallback_warned
    if settings.session_secret:
        return settings.session_secret
    if not _fallback_warned:
        logger.warning(
            "SESSION_SECRET is not configured; using an ephemeral development secret. "
            "Set SESSION_SECRET before any multi-process or production use."
        )
        _fallback_warned = True
    return _FALLBACK_SESSION_SECRET


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def build_csrf_token(session_token: str, settings: Settings) -> str:
    """基于会话 Cookie 和服务端密钥派生 CSRF Token。

    浏览器通过 /me 获取；服务端每次从 Cookie 重新计算并做常量时间比较。
    不把会话凭据或 CSRF Token 写入日志。
    """
    secret = get_session_secret(settings).encode("utf-8")
    message = f"csrf:v1:{session_token}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def verify_csrf_token(provided: str, expected: str) -> bool:
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided, expected)


def session_expiry_epoch(settings: Settings) -> int:
    return int(time.time()) + settings.session_ttl_days * 86400


def session_expiry_datetime(expires_at: int) -> datetime:
    return datetime.fromtimestamp(expires_at, tz=timezone.utc)


def is_session_expired(expires_at: int) -> bool:
    return expires_at <= int(time.time())


def set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_days * 86400,
        expires=datetime.now(timezone.utc)
        + timedelta(days=settings.session_ttl_days),
        path="/",
        domain=settings.cookie_domain or None,
        secure=settings.effective_cookie_secure,
        httponly=True,
        samesite=settings.cookie_samesite,
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        domain=settings.cookie_domain or None,
        secure=settings.effective_cookie_secure,
        httponly=True,
        samesite=settings.cookie_samesite,
    )


def ensure_safe_origin(request: Request, settings: Settings) -> None:
    """对带 Origin 的请求做来源校验；没有 Origin 的本地脚本请求不额外拦截。"""
    origin = request.headers.get("origin")
    if not origin:
        return
    allowed = set(settings.cors_origins)
    request_origin = f"{request.url.scheme}://{request.url.netloc}"
    if origin not in allowed and origin != request_origin:
        raise AppError(
            "ORIGIN_NOT_ALLOWED",
            "请求来源未通过校验，请从本站页面重试。",
            status_code=403,
        )


@dataclass
class SessionContext:
    user: User
    session: AuthSession
    token: str
    csrf_token: str
