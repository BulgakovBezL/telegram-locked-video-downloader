from __future__ import annotations

from collections import namedtuple
import os
import platform
import sys


_PATCHED = False
UnameResult = namedtuple("uname_result", "system node release version machine processor")


def apply_windows_platform_workaround() -> None:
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
