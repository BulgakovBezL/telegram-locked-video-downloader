"""Обратно-совместимый фасад платформенного патча.

Реальная реализация переехала в пакеты ``windows`` и ``ubuntu`` (выбор —
``tg_downloader.platform_runtime``). Этот модуль оставлен, потому что патч
намеренно применяется в нескольких точках входа: ``app.py``, ``downloader.py``,
``sitecustomize.py``, ``run_with_platform_workaround.py`` — каждая закрывает
свой сценарий запуска (GUI / frozen / build / интерпретатор). Не схлопывать
эти вызовы — см. AGENTS.md.
"""

from __future__ import annotations

from .platform_runtime import apply_platform_workaround, get_windows_release


def apply_windows_platform_workaround() -> None:
    apply_platform_workaround()


__all__ = ["apply_windows_platform_workaround", "get_windows_release"]
