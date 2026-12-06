"""Bound outbound calls in the public preview across process restarts."""

from contextlib import closing
from functools import lru_cache
from pathlib import Path
import sqlite3
from typing import Literal

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import AppError


@lru_cache(maxsize=2)
def _postgres_ledger(database_url: str):
    return create_engine(database_url, pool_pre_ping=True, pool_size=1, max_overflow=1)


def reserve_preview_call(
    ledger: Path | None,
    provider: Literal["llm", "zhihu"],
    limit: int | None,
    *,
    database_url: str = "",
) -> None:
    if limit is None:
        return

    try:
        if database_url.startswith("postgresql+"):
            with _postgres_ledger(database_url).begin() as connection:
                reservation = connection.execute(
                    text("""INSERT INTO external_calls (provider, used)
                    SELECT :provider, 1 WHERE :limit > 0
                    ON CONFLICT (provider) DO UPDATE SET used = external_calls.used + 1
                    WHERE external_calls.used < :limit"""),
                    {"provider": provider, "limit": limit},
                )
        else:
            if ledger is None:
                raise AppError("PREVIEW_QUOTA_UNAVAILABLE", "演示额度暂不可用。", status_code=503)
            with closing(sqlite3.connect(ledger)) as connection, connection:
                connection.execute(
                    """CREATE TABLE IF NOT EXISTS external_calls (
                        provider TEXT PRIMARY KEY,
                        used INTEGER NOT NULL
                    )"""
                )
                reservation = connection.execute(
                    """INSERT INTO external_calls (provider, used)
                    SELECT ?, 1 WHERE ? > 0
                    ON CONFLICT (provider) DO UPDATE SET used = used + 1 WHERE used < ?""",
                    (provider, limit, limit),
                )
    except (sqlite3.Error, SQLAlchemyError) as exc:
        raise AppError("PREVIEW_QUOTA_UNAVAILABLE", "演示额度暂不可用。", status_code=503) from exc
    if reservation.rowcount != 1:
        raise AppError(
            "PREVIEW_QUOTA_EXHAUSTED", "评委体验的真实接口调用额度已用完。", status_code=429
        )
