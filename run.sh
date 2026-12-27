#!/usr/bin/env sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"

PORT=${PORT:-8000}

if command -v npm >/dev/null 2>&1; then
    if [ ! -d frontend/node_modules ]; then
        npm --prefix frontend install --no-audit --no-fund
    fi
    npm --prefix frontend run build
elif [ ! -f frontend/dist/index.html ]; then
    echo "Node.js/npm is required to build the frontend. Install Node.js 20+ or provide frontend/dist first." >&2
    exit 1
fi

exec python -m uvicorn api.main:app --host "${HOST:-127.0.0.1}" --port "$PORT"
