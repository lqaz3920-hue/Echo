from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    display_name: str


class SessionInfo(BaseModel):
    expires_at: datetime
    anonymous: bool = True
    cookie_secure: bool
    same_site: str


class SessionLimits(BaseModel):
    anonymous_session: bool = True
    recoverable_after_browser_clear: bool = False
    recoverable_after_device_change: bool = False
    local_development_only: bool = True


class MeResponse(BaseModel):
    user: UserRead
    session: SessionInfo
    csrf_token: str
    limits: SessionLimits
    notices: list[str] = Field(default_factory=list)


class LogoutResponse(BaseModel):
    ok: bool = True
    message: str = "匿名会话已结束。"
