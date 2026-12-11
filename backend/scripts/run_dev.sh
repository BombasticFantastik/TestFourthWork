#!/usr/bin/env bash
# Запуск сервера разработки с автоперезагрузкой.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

PYTHON="${PYTHON:-python3}"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"

exec "$PYTHON" -m uvicorn app.main:app --host "$HOST" --port "$PORT" --reload
