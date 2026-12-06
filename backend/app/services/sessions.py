from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    SessionContext,
    build_csrf_token,
    generate_session_token,
    hash_session_token,
    session_expiry_datetime,
    session_expiry_epoch,
)
from app.db.models import AuthSession, User, utcnow
from app.schemas.session import (
    MeResponse,
    SessionInfo,
    SessionLimits,
    UserRead,
)


def create_anonymous_session(db: Session) -> SessionContext:
    settings = get_settings()
    token = generate_session_token()
    user = User(display_name="匿名访客")
    session = AuthSession(
        user=user,
        token_hash=hash_session_token(token),
        expires_at=session_expiry_epoch(settings),
    )
    db.add(session)
    db.commit()
    db.refresh(user)
    db.refresh(session)
    return SessionContext(
        user=user,
        session=session,
        token=token,
        csrf_token=build_csrf_token(token, settings),
    )


def revoke_session(db: Session, context: SessionContext) -> None:
    context.session.revoked_at = utcnow()
    db.add(context.session)
    db.commit()


def build_me_response(context: SessionContext) -> MeResponse:
    settings = get_settings()
    return MeResponse(
        user=UserRead.model_validate(context.user),
        session=SessionInfo(
            expires_at=session_expiry_datetime(context.session.expires_at),
            cookie_secure=settings.effective_cookie_secure,
            same_site=settings.cookie_samesite,
        ),
        csrf_token=context.csrf_token,
        limits=SessionLimits(),
        notices=[
            "当前是匿名会话：记录只与这个浏览器中的会话 Cookie 绑定。",
            "清除浏览器数据、使用无痕窗口或更换设备后，暂时可能无法找回记录。",
            "当前为黑客松评委体验版本：公网可访问，但仅接受虚构内容演示。",
        ],
    )
