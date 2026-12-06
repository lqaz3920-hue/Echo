"""Create a consistent SQLite backup with integrity verification.

Usage (inside the container):
  python scripts/backup_sqlite.py \
    --source /data/app.db --output-dir /backups

Only prints the path, size and integrity result; never prints database contents.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="/data/app.db")
    parser.add_argument("--output-dir", default="/backups")
    args = parser.parse_args()

    source = Path(args.source)
    output_dir = Path(args.output_dir)
    if not source.is_file():
        print(f"source_missing: {source}")
        return 2
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    target = output_dir / f"app-{stamp}.db"
    suffix = 1
    while target.exists():
        target = output_dir / f"app-{stamp}-{suffix}.db"
        suffix += 1

    src = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
    dst = sqlite3.connect(target.as_posix())
    try:
        with dst:
            src.backup(dst)
    finally:
        src.close()
        dst.close()

    check = sqlite3.connect(f"file:{target.as_posix()}?mode=ro", uri=True)
    try:
        integrity = check.execute("pragma integrity_check").fetchone()[0]
    finally:
        check.close()

    print(f"backup_path: {target}")
    print(f"backup_bytes: {target.stat().st_size}")
    print(f"integrity_check: {integrity}")
    return 0 if integrity == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
