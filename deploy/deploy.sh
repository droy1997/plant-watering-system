#!/usr/bin/env bash
# Copy the app to the home server and (re)start it with Docker Compose.
#
#   deploy/deploy.sh                 deploy to the default host
#   DEPLOY_HOST=user@host deploy/deploy.sh
#
# The server keeps its own .env (secrets) and data/ (history); neither is overwritten.
set -euo pipefail

HOST="${DEPLOY_HOST:-debasmit-roy@droy-latitude}"
DIR="${DEPLOY_DIR:-services/plants}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "Deploying to $HOST:~/$DIR"
ssh "$HOST" "mkdir -p '$DIR/data' && chmod 700 '$DIR'"
rsync -a --delete \
  --exclude .venv --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache \
  "$ROOT/server/" "$HOST:$DIR/server/"
rsync -a "$ROOT/deploy/compose.yaml" "$ROOT/deploy/.env.example" "$HOST:$DIR/"

ssh "$HOST" bash -s -- "$DIR" <<'REMOTE'
set -euo pipefail
cd "$HOME/$1"
if [ ! -f .env ]; then
  echo "Missing ~/$1/.env: copy .env.example to .env there, fill it in, then deploy again." >&2
  exit 1
fi
chmod 600 .env
docker compose up -d --build --remove-orphans
docker image prune -f >/dev/null
docker compose ps
REMOTE
