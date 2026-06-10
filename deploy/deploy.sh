#!/usr/bin/env bash
# Idempotent production deploy for the boq3d stack. Run ON THE SERVER (where the repo is cloned).
# Co-exists with other stacks (e.g. pet_transport) and never touches them. The api container runs
# database migrations (alembic upgrade head) automatically on boot.
#
#   APP_DIR=/srv/boq3d ./deploy/deploy.sh      # or run from inside the repo
#
set -euo pipefail

APP_DIR="${APP_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
COMPOSE_FILE="docker-compose.prod.yml"
cd "$APP_DIR"

if [ ! -f .env ]; then
  echo "ERROR: $APP_DIR/.env not found — copy .env.prod.example → .env and fill in secrets." >&2
  exit 1
fi

echo "▶ boq3d deploy @ $APP_DIR"
if [ -d .git ]; then
  echo "  current: $(git rev-parse --short HEAD)"
  git fetch --prune origin
  git checkout main
  git pull --ff-only origin main
  echo "  updated: $(git rev-parse --short HEAD)"
fi

echo "▶ building + starting (migrations run on api boot)…"
docker compose -f "$COMPOSE_FILE" --env-file .env up -d --build

docker image prune -f >/dev/null 2>&1 || true

echo "▶ status:"
docker compose -f "$COMPOSE_FILE" ps
echo "✓ done. Frontend → \${WEB_BIND:-127.0.0.1}:\${WEB_PORT:-8080} (front with deploy/nginx.boq3d.conf)."
