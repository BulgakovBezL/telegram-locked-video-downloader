from __future__ import annotations

from pathlib import Path
import platform


def apply_platform_workaround() -> None:
    """На Linux патчить `platform.*` не нужно — это no-op."""
    return


def pyrogram_system_version() -> str:
    return f"{platform.system()} {platform.release()}"


def sanitize_file_name(file_name: str) -> str:
    # В путях POSIX недопустимы только разделитель '/' и NUL/управляющие символы.
    clean_name = Path(file_name).name
    clean_name = "".join(
        "_" if char == "/" or ord(char) < 32 else char for char in clean_name
    ).strip()

    return clean_name or "telegram-media"
