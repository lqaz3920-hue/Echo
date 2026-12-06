from __future__ import annotations

import logging
import re
import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import (
    analysis,
    demo,
    diff,
    events,
    experience,
    health,
    invites,
    meta,
    session,
    understanding,
    worlds,
    zhihu,
)
from app.core.config import get_settings
from app.core.errors import AppError, app_error_handler
from app.core.logging import configure_logging

logger = logging.getLogger(__name__)

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def _request_id_from_header(value: str | None) -> str:
    if value and _REQUEST_ID_PATTERN.fullmatch(value):
        return value
    return uuid.uuid4().hex


async def _validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    fields = []
    for error in exc.errors():
        location = [
            str(part) for part in error.get("loc", []) if part not in {"body", "query"}
        ]
        fields.append(
            {
                "field": ".".join(location) or "request",
                "message": error.get("msg", "格式不正确"),
                "type": error.get("type", "validation_error"),
            }
        )
    # 不回显请求体，避免把私人叙述写进错误响应或日志。
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "提交内容不完整或格式不正确。",
                "request_id": getattr(request.state, "request_id", None),
                "details": {"fields": fields},
            }
        },
    )


async def _database_error_handler(
    request: Request, exc: SQLAlchemyError
) -> JSONResponse:
    # 只记录异常类型和路径，不记录 SQL、参数或用户内容。
    logger.error(
        "database error type=%s path=%s rid=%s",
        type(exc).__name__,
        request.url.path,
        getattr(request.state, "request_id", None),
    )
    return JSONResponse(
        status_code=503,
        content={
            "error": {
                "code": "DATABASE_NOT_READY",
                "message": "数据库暂时不可用，请确认已完成 alembic upgrade head 后重试。",
                "request_id": getattr(request.state, "request_id", None),
            }
        },
    )


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "starting app=%s version=%s env=%s stage=%s",
            settings.app_name,
            settings.app_version,
            settings.app_env,
            settings.stage,
        )
        yield
        logger.info("stopping app=%s", settings.app_name)

    app = FastAPI(
        title=settings.app_name,
        description=settings.project_name,
        version=settings.app_version,
        docs_url="/docs" if settings.debug else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-CSRF-Token", "X-Request-ID"],
        expose_headers=["X-Request-ID", "X-Process-Time-Ms"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = _request_id_from_header(
            request.headers.get("X-Request-ID")
        )
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.1f}"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if request.url.path.startswith("/api/") or request.url.path == "/health":
            response.headers.setdefault("Cache-Control", "no-store")
        # 不记录请求体、查询串或头部，避免私人内容和密钥进入日志。
        logger.info(
            "%s %s -> %s %.1fms rid=%s",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            request_id,
        )
        return response

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(SQLAlchemyError, _database_error_handler)

    app.include_router(health.router)
    app.include_router(meta.router, prefix=settings.api_prefix)
    app.include_router(session.router, prefix=settings.api_prefix)
    app.include_router(events.router, prefix=settings.api_prefix)
    app.include_router(analysis.router, prefix=settings.api_prefix)
    app.include_router(worlds.router, prefix=settings.api_prefix)
    app.include_router(zhihu.router, prefix=settings.api_prefix)
    app.include_router(invites.router, prefix=settings.api_prefix)
    app.include_router(diff.router, prefix=settings.api_prefix)
    app.include_router(experience.router, prefix=settings.api_prefix)
    app.include_router(understanding.router, prefix=settings.api_prefix)
    app.include_router(demo.router, prefix=settings.api_prefix)

    _mount_frontend(app, settings.frontend_dist_path)
    return app


def _mount_frontend(app: FastAPI, dist_dir) -> None:
    """生产模式下由 FastAPI 托管构建后的 SPA；开发模式返回提示。"""
    index_file = dist_dir / "index.html"
    assets_dir = dist_dir / "assets"

    if index_file.is_file():
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str):
            # 未定义的 API 路径必须返回 404，不能被 SPA 的 index.html 吞掉。
            if full_path.startswith(("api/", "health", "docs", "openapi.json")):
                raise HTTPException(status_code=404, detail="Not Found")

            candidate = (dist_dir / full_path).resolve()
            dist_root = dist_dir.resolve()
            if candidate.is_file() and candidate.is_relative_to(dist_root):
                return FileResponse(candidate)
            return FileResponse(index_file)

        return

    @app.get("/", include_in_schema=False)
    def dev_root() -> dict:
        return {
            "message": "API is running. Start the Vite dev server for the web UI.",
            "docs": "/docs",
            "health": "/health",
            "meta": "/api/v1/meta",
            "frontend_dev": "http://127.0.0.1:5173",
            "stage": get_settings().stage,
        }


app = create_app()
