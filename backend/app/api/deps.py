from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    SessionContext,
    build_csrf_token,
    ensure_safe_origin,
    hash_session_token,
    is_session_expired,
    verify_csrf_token,
)
from app.db.models import AuthSession, User, utcnow
from app.db.session import get_db


def get_optional_session(
    request: Request,
    db: Session = Depends(get_db),
) -> SessionContext | None:
    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None

    token_hash = hash_session_token(token)
    session = db.execute(
        select(AuthSession).where(
            AuthSession.token_hash == token_hash,
            AuthSession.revoked_at.is_(None),
        )
    ).scalar_one_or_none()
    if session is None:
        return None

    if is_session_expired(session.expires_at):
        session.revoked_at = utcnow()
        db.commit()
        return None

    user = db.get(User, session.user_id)
    if user is None:
        return None

    return SessionContext(
        user=user,
        session=session,
        token=token,
        csrf_token=build_csrf_token(token, settings),
    )


def get_current_session(
    context: SessionContext | None = Depends(get_optional_session),
) -> SessionContext:
    if context is None:
        raise AppError(
            "SESSION_REQUIRED",
            "匿名会话已失效，请刷新页面重新建立会话。",
            status_code=401,
        )
    return context


def require_csrf(
    request: Request,
    context: SessionContext = Depends(get_current_session),
) -> SessionContext:
    settings = get_settings()
    ensure_safe_origin(request, settings)
    provided = request.headers.get("X-CSRF-Token", "")
    if not verify_csrf_token(provided, context.csrf_token):
        raise AppError(
            "CSRF_INVALID",
            "安全校验失败，请刷新页面后重试。",
            status_code=403,
        )
    return context
