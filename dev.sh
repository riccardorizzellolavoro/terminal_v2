#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_PY="$BACKEND_DIR/.venv/bin/python"

if [ ! -x "$VENV_PY" ]; then
  echo "[OpenDesk] Creating Python virtual environment..."
  python3 -m venv "$BACKEND_DIR/.venv"
  "$VENV_PY" -m pip install -r "$BACKEND_DIR/requirements.txt"
fi

if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "[OpenDesk] Installing frontend dependencies..."
  (cd "$FRONTEND_DIR" && npm install)
fi

trap 'kill 0' EXIT

echo "[OpenDesk] Starting FastAPI backend on http://127.0.0.1:8000 ..."
(cd "$BACKEND_DIR" && "$VENV_PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload) &

echo "[OpenDesk] Starting Next.js frontend on http://localhost:3000 ..."
(cd "$FRONTEND_DIR" && npm run dev) &

echo "[OpenDesk] Terminal ready at http://localhost:3000"
wait
