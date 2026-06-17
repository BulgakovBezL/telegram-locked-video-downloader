r"""
TELEGRAM LOCKED MEDIA DOWNLOADER
==================================

CLI-обертка над desktop/backend-версией.

Для обычного использования теперь лучше запускать:
.\venv\Scripts\pythonw.exe app.py

CLI оставлен для отладки и аварийного сценария.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from tg_downloader import ConfigError, DownloadError, DownloadRequest, download_media, load_app_config


TARGET_LINK = ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Скачивание медиа из Telegram по ссылке на сообщение."
    )
    parser.add_argument("link", nargs="?", help="Ссылка на сообщение Telegram")
    parser.add_argument(
        "filename",
        nargs="?",
        help="Имя итогового файла (старый positional-формат)",
    )
    parser.add_argument(
        "folder",
        nargs="?",
        help="Папка загрузки (старый positional-формат, только третьим аргументом)",
    )
    parser.add_argument(
        "-f",
        "--filename",
        dest="filename_override",
        help="Имя итогового файла",
    )
    parser.add_argument(
        "-d",
        "--folder",
        "--dir",
        dest="folder_override",
        help="Папка, куда сохранить файл",
    )
    return parser.parse_args()


def resolve_request(args: argparse.Namespace, default_dir: Path) -> DownloadRequest:
    link = args.link or TARGET_LINK
    if not link:
        raise DownloadError("Ссылка не передана. Укажи её аргументом командной строки.")

    custom_filename = args.filename_override or args.filename
    download_dir = args.folder_override or args.folder or str(default_dir)

    return DownloadRequest(
        link=link,
        custom_filename=custom_filename,
        download_dir=Path(download_dir),
    )


def cli_event_printer(event: dict) -> None:
    kind = event.get("kind")
    if kind == "progress":
        print(f'{event["percent"]:.1f}%...', end="\r")
        return

    if kind == "log":
        print(event["message"])


def main() -> int:
    args = parse_args()
    config = load_app_config()
    request = resolve_request(args, config.default_download_dir)

    if args.link:
        print(f"Используется ссылка из аргумента: {request.link}")
    else:
        print(f"Используется ссылка из настроек: {request.link}")

    if request.custom_filename:
        print(f"Используется имя файла: {request.custom_filename}")

    print(f"Папка загрузки: {request.download_dir}")

    result = download_media(
        config,
        request,
        event_callback=cli_event_printer,
        allow_interactive_login=True,
    )
    files = result.get("files") or [
        {"file_path": result["file_path"], "file_name": result["file_name"]}
    ]
    if len(files) == 1:
        print(f'\nГотово! Файл сохранен: {files[0]["file_path"]}')
    else:
        print(f"\nГотово! Файлов сохранено: {len(files)}")
        for file_info in files:
            print(f'- {file_info["file_path"]}')
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n\n❌ Прервано пользователем. Выход...")
    except (ConfigError, DownloadError) as error:
        print(f"\n\n❌ {error}")
    except Exception as error:
        print(f"\n\n❌ Произошла ошибка: {error}")
