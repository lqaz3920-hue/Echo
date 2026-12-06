from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    database_status = "unavailable"
    migration_version: str | None = None

    try:
        db.execute(text("SELECT 1"))
        database_status = "ok"
        try:
            migration_version = db.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one_or_none()
        except SQLAlchemyError:
            migration_version = None
    except SQLAlchemyError:
        database_status = "unavailable"

    return {
        "status": "ok" if database_status == "ok" else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "stage": settings.stage,
        "checks": {
            "api": "ok",
            "database": database_status,
            "migration": migration_version or "not_applied",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
