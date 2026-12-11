#!/usr/bin/env bash
# Запуск «полноценного» сервера для приёмочных тестов (без --reload).
# Важно: in-memory store не разделяется между worker'ами, поэтому worker один.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

PYTHON="${PYTHON:-python3}"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"

exec "$PYTHON" -m uvicorn app.main:app --host "$HOST" --port "$PORT" --log-level info
