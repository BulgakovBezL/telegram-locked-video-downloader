from __future__ import annotations

try:
    from tg_downloader.platform_compat import apply_windows_platform_workaround

    apply_windows_platform_workaround()
except Exception:
    pass
