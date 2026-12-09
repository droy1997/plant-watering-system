#!/usr/bin/env bash
# Copy the app to the home server and (re)start it. The server's .env and data/ are kept.
set -euo pipefail

HOST="${DEPLOY_HOST:-debasmit-roy@droy-latitude}"
DIR="${DEPLOY_DIR:-services/plants}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# One shared connection: the server's firewall rate-limits new SSH connections.
SOCKET="$(mktemp -u "${TMPDIR:-/tmp}/plants-deploy.XXXXXX")"
SSH=(ssh -o ControlMaster=auto -o ControlPath="$SOCKET" -o ControlPersist=60)
trap '"${SSH[@]}" -O exit "$HOST" 2>/dev/null || true' EXIT

echo "Deploying to $HOST:~/$DIR"
"${SSH[@]}" "$HOST" "mkdir -p '$DIR/data' && chmod 700 '$DIR'"
rsync -a --delete -e "${SSH[*]}" \
  --exclude .venv --exclude __pycache__ --exclude .pytest_cache --exclude .ruff_cache \
  "$ROOT/server/" "$HOST:$DIR/server/"
rsync -a -e "${SSH[*]}" "$ROOT/deploy/compose.yaml" "$ROOT/deploy/.env.example" "$HOST:$DIR/"

"${SSH[@]}" "$HOST" bash -s -- "$DIR" <<'REMOTE'
set -euo pipefail
cd "$HOME/$1"
if [ ! -f .env ]; then
  echo "Missing ~/$1/.env: copy .env.example to .env there, fill it in, then deploy again." >&2
  exit 1
fi
chmod 600 .env
docker compose up -d --build --remove-orphans
docker compose ps
REMOTE
