#!/bin/sh
set -eu

mkdir -p /data /backups

echo "running database migrations"
python -m alembic upgrade head

echo "starting api on 0.0.0.0:8000"
exec python -m uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --proxy-headers \
  --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-*}"
