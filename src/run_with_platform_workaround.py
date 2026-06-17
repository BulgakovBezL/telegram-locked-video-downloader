from __future__ import annotations

import runpy
import sys

from tg_downloader.platform_compat import apply_windows_platform_workaround


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: run_with_platform_workaround.py <module> [args...]")

    module_name = sys.argv[1]
    sys.argv = [module_name, *sys.argv[2:]]
    apply_windows_platform_workaround()
    runpy.run_module(module_name, run_name="__main__", alter_sys=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
