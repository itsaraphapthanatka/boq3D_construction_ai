#!/bin/sh
set -e

echo "Running database migrations (alembic upgrade head)..."
alembic upgrade head

echo "Starting API server..."
exec gunicorn boq.main:app \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --workers "${WEB_CONCURRENCY:-2}" \
  --access-logfile - \
  --error-logfile -
