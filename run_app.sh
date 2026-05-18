#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FASTAPI_HOST="${FASTAPI_HOST:-127.0.0.1}"
FASTAPI_PORT="${FASTAPI_PORT:-8000}"
STREAMLIT_HOST="${STREAMLIT_HOST:-127.0.0.1}"
STREAMLIT_PORT="${STREAMLIT_PORT:-8501}"
FASTAPI_URL="http://${FASTAPI_HOST}:${FASTAPI_PORT}"

cd "$APP_DIR"

cleanup() {
  if [[ -n "${FASTAPI_PID:-}" ]] && kill -0 "$FASTAPI_PID" 2>/dev/null; then
    kill "$FASTAPI_PID"
    wait "$FASTAPI_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

echo "Starting FastAPI at ${FASTAPI_URL}"
python3 -m uvicorn fastapi_app:app --host "$FASTAPI_HOST" --port "$FASTAPI_PORT" &
FASTAPI_PID="$!"

echo "Waiting for FastAPI to become ready"
for _ in {1..30}; do
  if curl -fsS "${FASTAPI_URL}/health" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

if ! curl -fsS "${FASTAPI_URL}/health" >/dev/null 2>&1; then
  echo "FastAPI did not become ready at ${FASTAPI_URL}" >&2
  exit 1
fi

echo "Starting Streamlit at http://${STREAMLIT_HOST}:${STREAMLIT_PORT}"
FASTAPI_URL="$FASTAPI_URL" streamlit run streamlit_app.py \
  --server.address "$STREAMLIT_HOST" \
  --server.port "$STREAMLIT_PORT"
