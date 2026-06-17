#!/usr/bin/env bash
set -euo pipefail

# Запуск GUI на Ubuntu/Linux из venv в корне проекта.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_ROOT="$(dirname "$SCRIPT_DIR")"
PROJECT_ROOT="$(dirname "$SRC_ROOT")"

PY="$PROJECT_ROOT/venv/bin/python"
if [ ! -x "$PY" ]; then
  PY="python3"
fi

exec "$PY" "$SRC_ROOT/app.py" "$@"
