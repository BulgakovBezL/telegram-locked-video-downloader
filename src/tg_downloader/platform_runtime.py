"""Выбор платформенной реализации в рантайме.

Под Windows подгружает пакет ``windows``, под остальными ОС — ``ubuntu``.
Оба пакета лежат рядом с ``tg_downloader`` в ``src/`` и предоставляют один и
тот же набор функций. Импорты обеих веток статичны намеренно — так PyInstaller
кладёт в сборку оба пакета (нужный выбирается на старте).
"""

from __future__ import annotations

import os

if os.name == "nt":
    from windows import platform_support as _impl
else:
    from ubuntu import platform_support as _impl


def apply_platform_workaround() -> None:
    _impl.apply_platform_workaround()


def pyrogram_system_version() -> str:
    return _impl.pyrogram_system_version()


def sanitize_file_name(file_name: str) -> str:
    return _impl.sanitize_file_name(file_name)


def get_windows_release() -> str:
    getter = getattr(_impl, "get_windows_release", None)
    return getter() if getter else ""
