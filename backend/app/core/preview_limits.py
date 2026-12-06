"""Bound outbound calls in the public preview across process restarts."""

from contextlib import closing
from pathlib import Path
import sqlite3
from typing import Literal

from app.core.errors import AppError


def reserve_preview_call(
    ledger: Path | None, provider: Literal["llm", "zhihu"], limit: int | None
) -> None:
    if limit is None:
        return
    if ledger is None:
        raise AppError("PREVIEW_QUOTA_UNAVAILABLE", "演示额度暂不可用。", status_code=503)

    try:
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
    except sqlite3.Error as exc:
        raise AppError("PREVIEW_QUOTA_UNAVAILABLE", "演示额度暂不可用。", status_code=503) from exc
    if reservation.rowcount != 1:
        raise AppError(
            "PREVIEW_QUOTA_EXHAUSTED", "评委体验的真实接口调用额度已用完。", status_code=429
        )
