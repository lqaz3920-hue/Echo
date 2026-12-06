from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_session, get_optional_session, require_csrf
from app.core.config import get_settings
from app.core.security import (
    SessionContext,
    clear_session_cookie,
    ensure_safe_origin,
    set_session_cookie,
)
from app.db.session import get_db
from app.schemas.session import LogoutResponse, MeResponse
from app.services.sessions import (
    build_me_response,
    create_anonymous_session,
    revoke_session,
)

router = APIRouter(tags=["session"])


@router.post("/session", response_model=MeResponse)
def create_session(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    existing: SessionContext | None = Depends(get_optional_session),
) -> MeResponse:
    """建立或复用匿名会话。

    不接受前端传入 user_id；身份只来自服务端会话 Cookie。
    """
    settings = get_settings()
    ensure_safe_origin(request, settings)

    context = existing or create_anonymous_session(db)
    set_session_cookie(response, context.token, settings)
    return build_me_response(context)


@router.get("/me", response_model=MeResponse)
def get_me(
    context: SessionContext = Depends(get_current_session),
) -> MeResponse:
    return build_me_response(context)


@router.post("/session/logout", response_model=LogoutResponse)
def logout(
    response: Response,
    db: Session = Depends(get_db),
    context: SessionContext = Depends(require_csrf),
) -> LogoutResponse:
    settings = get_settings()
    revoke_session(db, context)
    clear_session_cookie(response, settings)
    return LogoutResponse()
