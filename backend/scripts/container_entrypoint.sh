#!/bin/sh
set -eu

mkdir -p /data /backups

echo "running database migrations"
python -m alembic upgrade head

port="${PORT:-8000}"
echo "starting api on 0.0.0.0:${port}"
exec python -m uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "$port" \
  --proxy-headers \
  --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-*}"
