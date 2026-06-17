from __future__ import annotations

from pathlib import Path
import datetime as dt
import json
import sys
import threading
import traceback

from tg_downloader.platform_compat import apply_windows_platform_workaround
from tg_downloader.runtime import get_app_dir


def startup_log(message: str) -> None:
    try:
        timestamp = dt.datetime.now().isoformat(timespec="seconds")
        log_path = get_app_dir() / "tg-downloader.log"
        log_path.write_text("", encoding="utf-8") if not log_path.exists() else None
        with log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(f"{timestamp} {message}\n")
    except Exception:
        pass


def log_unhandled_exception(exc_type, exc_value, exc_traceback) -> None:
    formatted = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    startup_log(f"unhandled exception:\n{formatted}")
    sys.__excepthook__(exc_type, exc_value, exc_traceback)


sys.excepthook = log_unhandled_exception
startup_log("process started")
apply_windows_platform_workaround()
startup_log("platform workaround applied")
startup_log("importing webview")

import webview

startup_log("webview imported")

from tg_downloader import (
    ConfigError,
    DownloadError,
    DownloadRequest,
    download_media,
    load_app_config,
    load_settings,
    save_settings,
)
from tg_downloader.runtime import get_resource_path

WINDOW_WIDTH = 500
WINDOW_COLLAPSED_HEIGHT = 184
WINDOW_EXPANDED_HEIGHT = 332


class DesktopApi:
    def __init__(self) -> None:
        self.config = load_app_config()
        self.window: webview.Window | None = None
        self.download_thread: threading.Thread | None = None
        self.download_lock = threading.Lock()
        self.settings_lock = threading.Lock()
        self.log_panel_visible = False

    def attach_window(self, window: webview.Window) -> None:
        self.window = window

    def get_initial_state(self) -> dict:
        settings = load_settings(self.config.settings_path)
        download_dir = settings.get("download_dir") or str(self.config.default_download_dir)

        return {
            "downloadDir": download_dir,
            "envPath": str(self.config.env_path),
            "sessionPath": str(self.config.session_file_path),
            "configured": self.config.is_configured,
            "sessionExists": self.config.session_file_path.exists(),
        }

    def select_folder(self, current_dir: str | None = None) -> dict:
        self._ensure_window()

        initial_dir = current_dir or self.get_initial_state()["downloadDir"]
        result = self.window.create_file_dialog(
            webview.FOLDER_DIALOG,
            directory=initial_dir,
        )

        if not result:
            return {"cancelled": True}

        selected_dir = result[0]
        self._update_settings(download_dir=selected_dir)
        return {"cancelled": False, "path": selected_dir}

    def start_download(self, payload: dict) -> dict:
        request = DownloadRequest(
            link=str(payload.get("link", "")).strip(),
            custom_filename=normalize_optional_string(payload.get("filename")),
            download_dir=Path(
                str(payload.get("folder") or self.get_initial_state()["downloadDir"]).strip()
            ),
        )

        with self.download_lock:
            if self.download_thread and self.download_thread.is_alive():
                raise DownloadError("Скачивание уже идет.")

            self.download_thread = threading.Thread(
                target=self._download_worker,
                args=(request,),
                daemon=True,
            )
            self.download_thread.start()

        return {"started": True}

    def close_app(self) -> bool:
        self._ensure_window()
        self.window.destroy()
        return True

    def show_log_panel(self) -> dict:
        self._ensure_window()

        if self.log_panel_visible:
            return {"expanded": False, "height": self.window.height}

        self.window.resize(WINDOW_WIDTH, WINDOW_EXPANDED_HEIGHT)
        self.log_panel_visible = True
        return {"expanded": True, "height": WINDOW_EXPANDED_HEIGHT}

    def _download_worker(self, request: DownloadRequest) -> None:
        try:
            self._update_settings(download_dir=str(request.download_dir))
            self._emit_event({"kind": "lifecycle", "state": "started"})

            result = download_media(
                config=self.config,
                request=request,
                event_callback=self._emit_event,
            )
            self._emit_event({"kind": "result", "status": "success", **result})
        except (ConfigError, DownloadError) as error:
            self._emit_event(
                {
                    "kind": "result",
                    "status": "error",
                    "message": str(error),
                }
            )
        except Exception as error:
            self._emit_event(
                {
                    "kind": "result",
                    "status": "error",
                    "message": f"Непредвиденная ошибка: {error}",
                }
            )
        finally:
            self._emit_event({"kind": "lifecycle", "state": "finished"})

    def _emit_event(self, payload: dict) -> None:
        if not self.window:
            return

        # ensure_ascii=True намеренно: pywebview (GTK/WebKit2) передаёт в
        # evaluate_javascript длину скрипта в символах, а WebKit ждёт в байтах.
        # При кириллице в payload скрипт обрезается ("Unexpected end of script").
        # ASCII-кодирование (\uXXXX) делает len в символах == len в байтах.
        script = (
            "window.desktopApp && window.desktopApp.onBackendEvent("
            f"{json.dumps(payload)}"
            ");"
        )
        self.window.evaluate_js(script)

    def persist_window_position(self, x: int, y: int) -> None:
        self._update_settings(window_position={"x": x, "y": y})

    def persist_current_window_position(self) -> None:
        self._ensure_window()
        self.persist_window_position(self.window.x, self.window.y)

    def _update_settings(self, **updates) -> None:
        with self.settings_lock:
            settings = load_settings(self.config.settings_path)
            settings.update(updates)
            save_settings(self.config.settings_path, settings)

    def _ensure_window(self) -> None:
        if not self.window:
            raise RuntimeError("Окно pywebview еще не создано.")


def normalize_optional_string(value) -> str | None:
    if value is None:
        return None

    text = str(value).strip()
    return text or None


def get_initial_window_position(config) -> tuple[int, int] | None:
    settings = load_settings(config.settings_path)
    raw_position = settings.get("window_position")

    if not isinstance(raw_position, dict):
        return None

    x = raw_position.get("x")
    y = raw_position.get("y")
    if not isinstance(x, int) or not isinstance(y, int):
        return None

    if is_position_visible(x, y, WINDOW_WIDTH, WINDOW_COLLAPSED_HEIGHT):
        return x, y

    return None


def is_position_visible(x: int, y: int, width: int, height: int) -> bool:
    left = x
    top = y
    right = x + width
    bottom = y + height

    for screen in webview.screens:
        screen_left = screen.x
        screen_top = screen.y
        screen_right = screen.x + screen.width
        screen_bottom = screen.y + screen.height

        intersects = (
            left < screen_right
            and right > screen_left
            and top < screen_bottom
            and bottom > screen_top
        )
        if intersects:
            return True

    return False


def on_window_moved(api: DesktopApi, x: int, y: int) -> None:
    api.persist_window_position(x, y)


def on_window_closing(window: webview.Window, api: DesktopApi) -> None:
    if window.x is None or window.y is None:
        return

    api.persist_current_window_position()


def main() -> None:
    startup_log("main entered")
    api = DesktopApi()
    startup_log(f"config loaded: app_dir={api.config.app_dir}")
    html_path = get_resource_path("tg-downloader.html")
    startup_log(f"html path: {html_path}")
    if not html_path.exists():
        raise FileNotFoundError(f"UI file not found: {html_path}")

    initial_position = get_initial_window_position(api.config)
    startup_log(f"initial position: {initial_position}")
    create_window_kwargs = {}
    if initial_position:
        create_window_kwargs["x"] = initial_position[0]
        create_window_kwargs["y"] = initial_position[1]

    startup_log("creating window")
    window = webview.create_window(
        "Telegram Locked Media Downloader",
        url=html_path.resolve().as_uri(),
        js_api=api,
        width=WINDOW_WIDTH,
        height=WINDOW_COLLAPSED_HEIGHT,
        min_size=(WINDOW_WIDTH, WINDOW_COLLAPSED_HEIGHT),
        resizable=False,
        frameless=True,
        easy_drag=False,
        **create_window_kwargs,
    )
    startup_log("window created")
    api.attach_window(window)
    window.events.moved += lambda x, y: on_window_moved(api, x, y)
    window.events.closing += lambda: on_window_closing(window, api)
    startup_log("starting webview")
    webview.start()
    startup_log("webview stopped")


if __name__ == "__main__":
    main()
