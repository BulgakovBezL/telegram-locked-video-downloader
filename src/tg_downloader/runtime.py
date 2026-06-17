from __future__ import annotations

from pathlib import Path
import sys


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_source_dir() -> Path:
    return Path(__file__).resolve().parent.parent


def get_app_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent

    return get_source_dir().parent


def get_resource_dir() -> Path:
    if is_frozen():
        bundle_dir = getattr(sys, "_MEIPASS", None)
        if bundle_dir:
            return Path(bundle_dir).resolve()

    return get_source_dir()


def get_resource_path(*parts: str) -> Path:
    return get_resource_dir().joinpath(*parts)
