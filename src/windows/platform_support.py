from __future__ import annotations

from collections import namedtuple
from pathlib import Path
import os
import platform
import sys


_PATCHED = False
UnameResult = namedtuple("uname_result", "system node release version machine processor")

# Символы и зарезервированные имена устройств, недопустимые в путях Windows/NTFS.
RESERVED_CHARS = '<>:"/\\|?*'
RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}


def apply_platform_workaround() -> None:
    """Патчит `platform.*` на чтение из `sys.getwindowsversion()` и env.

    В `--windowed` frozen-сборке без консоли стандартные `platform.*` вызовы
    дёргают subprocess и падают, из-за чего `pyrogram` не стартует. Патч
    идемпотентен и применяется в нескольких точках входа намеренно — см.
    AGENTS.md. На не-Windows это no-op.
    """
    global _PATCHED

    if _PATCHED or os.name != "nt":
        return

    platform.system = lambda: "Windows"
    platform.release = get_windows_release
    platform.version = get_windows_version
    platform.win32_ver = get_windows_win32_ver
    platform.machine = get_windows_machine
    platform.processor = get_windows_processor
    platform.uname = get_windows_uname

    if hasattr(platform, "_uname_cache"):
        platform._uname_cache = None

    _PATCHED = True


def get_windows_release() -> str:
    version = sys.getwindowsversion()

    if version.major == 10 and version.build >= 22000:
        return "11"

    return str(version.major)


def get_windows_version() -> str:
    version = sys.getwindowsversion()
    return f"{version.major}.{version.minor}.{version.build}"


def get_windows_win32_ver(
    release: str = "",
    version: str = "",
    csd: str = "",
    ptype: str = "",
) -> tuple[str, str, str, str]:
    return (
        release or get_windows_release(),
        version or get_windows_version(),
        csd,
        ptype,
    )


def get_windows_machine() -> str:
    return os.environ.get("PROCESSOR_ARCHITECTURE") or "AMD64"


def get_windows_processor() -> str:
    return os.environ.get("PROCESSOR_IDENTIFIER") or get_windows_machine()


def get_windows_uname():
    return UnameResult(
        "Windows",
        os.environ.get("COMPUTERNAME", ""),
        get_windows_release(),
        get_windows_version(),
        get_windows_machine(),
        get_windows_processor(),
    )


def pyrogram_system_version() -> str:
    return f"Windows {get_windows_release()}"


def sanitize_file_name(file_name: str) -> str:
    clean_name = Path(file_name).name.strip()
    clean_name = "".join(
        "_" if char in RESERVED_CHARS or ord(char) < 32 else char
        for char in clean_name
    ).rstrip(" .")

    if not clean_name:
        clean_name = "telegram-media"

    if Path(clean_name).stem.upper() in RESERVED_NAMES:
        clean_name = f"_{clean_name}"

    return clean_name
