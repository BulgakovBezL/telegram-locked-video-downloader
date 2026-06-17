#!/usr/bin/env bash
set -euo pipefail

# Системные зависимости для Ubuntu/Linux:
#  - GUI-движок pywebview: WebKitGTK + GObject-introspection;
#  - сборка нативных колёс (tgcrypto, PyGObject): build-essential, *-dev.
# Запускать с правами sudo (скрипт сам вызывает sudo).

sudo apt-get update

sudo apt-get install -y \
  python3 python3-venv python3-dev python3-pip \
  build-essential pkg-config \
  python3-gi python3-gi-cairo gir1.2-gtk-3.0 \
  libgirepository1.0-dev gobject-introspection libcairo2-dev

# Пакет WebKitGTK называется по-разному в разных релизах Ubuntu.
# Пробуем 4.1 (новые релизы), при неудаче откатываемся на 4.0.
if ! sudo apt-get install -y gir1.2-webkit2-4.1; then
  sudo apt-get install -y gir1.2-webkit2-4.0
fi

echo "Системные зависимости установлены."
echo "Дальше: python3 -m venv venv && source venv/bin/activate && pip install -r src/ubuntu/requirements.txt"
