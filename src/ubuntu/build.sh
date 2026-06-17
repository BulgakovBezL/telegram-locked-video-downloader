#!/usr/bin/env bash
set -euo pipefail

# Сборка onefile-бинаря под Linux через PyInstaller.
# На выходе ELF-исполняемый файл dist/tg-downloader (не .exe).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_ROOT="$(dirname "$SCRIPT_DIR")"
PROJECT_ROOT="$(dirname "$SRC_ROOT")"

DIST_DIR="$PROJECT_ROOT/dist"
BUILD_DIR="$PROJECT_ROOT/build"

PY="$PROJECT_ROOT/venv/bin/python"
if [ ! -x "$PY" ]; then
  PY="python3"
fi

export PYTHONPATH="$SRC_ROOT${PYTHONPATH:+:$PYTHONPATH}"

# Сборка идёт через раннер с платформенным патчем — симметрично Windows-сборке
# (на Linux патч это no-op, но точка входа одна и та же).
RUNNER="$SRC_ROOT/run_with_platform_workaround.py"

if ! "$PY" -c "import PyInstaller" >/dev/null 2>&1; then
  "$PY" "$RUNNER" pip install pyinstaller
fi

rm -rf "$BUILD_DIR"
mkdir -p "$DIST_DIR"
rm -f "$DIST_DIR/tg-downloader"

"$PY" "$RUNNER" PyInstaller.__main__ \
  --noconfirm \
  --clean \
  --onefile \
  --distpath "$DIST_DIR" \
  --workpath "$BUILD_DIR/work" \
  --specpath "$BUILD_DIR" \
  --name tg-downloader \
  --paths "$SRC_ROOT" \
  --hidden-import ubuntu.platform_support \
  --hidden-import windows.platform_support \
  --add-data "$SRC_ROOT/tg-downloader.html:." \
  --add-data "$SRC_ROOT/assets:assets" \
  "$SRC_ROOT/app.py"

# Кладём рядом с бинарём пользовательские конфиги, если они есть в корне проекта.
copy_if_missing() {
  local src="$1" dst="$2"
  if [ -f "$src" ] && [ ! -f "$dst" ]; then
    cp "$src" "$dst"
  fi
}

if [ -f "$PROJECT_ROOT/.env" ]; then
  copy_if_missing "$PROJECT_ROOT/.env" "$DIST_DIR/.env"
else
  copy_if_missing "$PROJECT_ROOT/.env.example" "$DIST_DIR/.env.example"
fi

copy_if_missing "$PROJECT_ROOT/settings.json" "$DIST_DIR/settings.json"

for session in "$PROJECT_ROOT"/*.session; do
  [ -e "$session" ] || continue
  copy_if_missing "$session" "$DIST_DIR/$(basename "$session")"
done

rm -rf "$BUILD_DIR"

echo "Done: $DIST_DIR/tg-downloader"
