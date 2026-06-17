from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
import asyncio
import os
import platform
import re

from .config import AppConfig
from .platform_compat import apply_windows_platform_workaround, get_windows_release


class DownloadError(RuntimeError):
    pass


EventCallback = Callable[[dict], None]
PyrogramClient = Any
DownloadItem = tuple[Any, str, Any]

DOWNLOADABLE_MEDIA_KINDS = (
    "video",
    "audio",
    "voice",
    "video_note",
    "document",
    "photo",
    "animation",
    "sticker",
)

MEDIA_TYPE_DEFAULTS = {
    "video": ("видео", ".mp4"),
    "audio": ("аудио", ".mp3"),
    "voice": ("голосовое сообщение", ".ogg"),
    "video_note": ("видеокружочек", ".mp4"),
    "document": ("документ", ""),
    "photo": ("фото", ".jpg"),
    "animation": ("анимация", ".mp4"),
    "sticker": ("стикер", ".webp"),
}

TEXT_FILE_EXT = ".md"

WINDOWS_RESERVED_CHARS = '<>:"/\\|?*'
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}


@dataclass(frozen=True)
class DownloadRequest:
    link: str
    download_dir: Path
    custom_filename: str | None = None


def download_media(
    config: AppConfig,
    request: DownloadRequest,
    event_callback: EventCallback | None = None,
) -> dict[str, Any]:
    config.require_credentials()

    link = request.link.strip()
    if not link:
        raise DownloadError("Ссылка пустая.")

    if not config.session_file_path.exists():
        raise DownloadError(
            "Файл сессии Telegram не найден. Для первого входа пока нужен один запуск CLI."
        )

    download_dir = resolve_download_dir(request.download_dir)
    custom_filename = normalize_optional_filename(request.custom_filename)

    return asyncio.run(
        _download_media_async(
            config=config,
            link=link,
            download_dir=download_dir,
            custom_filename=custom_filename,
            event_callback=event_callback,
        )
    )


def resolve_download_dir(download_dir: Path | str) -> Path:
    expanded = os.path.expandvars(os.path.expanduser(str(download_dir).strip()))
    if not expanded:
        raise DownloadError("Папка загрузки пустая.")
    return Path(expanded).resolve()


def normalize_optional_filename(file_name: str | None) -> str | None:
    if file_name is None:
        return None

    normalized = Path(file_name.strip()).name
    if not normalized:
        raise DownloadError("Имя файла пустое. Передай только имя файла, без папки.")

    return normalized


def parse_link(link: str) -> tuple[int | None, int | None]:
    match_c = re.search(r"t\.me/c/(\d+)/(\d+)(?:/(\d+))?", link)
    if match_c:
        if match_c.group(3):
            return int(f"-100{match_c.group(1)}"), int(match_c.group(3))
        return int(f"-100{match_c.group(1)}"), int(match_c.group(2))

    if "_" in link:
        parts = link.split("_")
        try:
            msg_id = int(parts[-1])
            chat_part = re.findall(r"(-?\d+)", parts[-2])
            if chat_part:
                return int(chat_part[-1]), msg_id
        except (ValueError, IndexError):
            pass

    return None, None


async def _download_media_async(
    config: AppConfig,
    link: str,
    download_dir: Path,
    custom_filename: str | None,
    event_callback: EventCallback | None,
) -> dict[str, Any]:
    emit(event_callback, kind="log", level="info", message="Разбор ссылки")

    chat_id, message_id = parse_link(link)
    if not chat_id or not message_id:
        raise DownloadError(
            "Не удалось распарсить ссылку. Нужна ссылка вида t.me/c/... или web.telegram.org/..."
        )

    emit(
        event_callback,
        kind="log",
        level="info",
        message=f"Парсинг: chat_id={chat_id}, message_id={message_id}",
    )

    Client = import_pyrogram_client()

    app = Client(
        str(config.session_base_path),
        api_id=config.api_id,
        api_hash=config.api_hash,
        system_version=get_pyrogram_system_version(),
    )

    async with app:
        emit(event_callback, kind="log", level="info", message="Загрузка списка чатов")

        dialogs_count = 0
        target_chat = None

        async for dialog in app.get_dialogs():
            dialogs_count += 1
            if dialog.chat.id in [
                chat_id,
                int(str(chat_id).replace("-100", "")),
                -int(str(chat_id).replace("-", "")),
            ]:
                target_chat = dialog.chat
                chat_id = dialog.chat.id
                emit(
                    event_callback,
                    kind="log",
                    level="ok",
                    message=f"Чат найден: {dialog.chat.title} (ID: {dialog.chat.id})",
                )
                break

        emit(
            event_callback,
            kind="log",
            level="info",
            message=f"Загружено диалогов: {dialogs_count}",
        )

        if not target_chat:
            raise DownloadError(
                "Чат не найден в твоих диалогах. Проверь доступ к каналу и правильность ссылки."
            )

        message = await fetch_message(app, chat_id, message_id, event_callback)
        download_items = await collect_download_items(app, chat_id, message, event_callback)
        message_text = extract_message_text(message)

        if not download_items and not message_text:
            raise DownloadError("В этом сообщении нет ни медиафайлов, ни текста.")

        download_dir.mkdir(parents=True, exist_ok=True)
        if len(download_items) > 1 and custom_filename:
            emit(
                event_callback,
                kind="log",
                level="info",
                message="В группе несколько файлов, поле имени файла игнорируется.",
            )

        used_file_paths: set[str] = set()
        downloaded_paths: list[Path] = []
        saved_files: list[dict[str, str]] = []
        total_items = len(download_items)

        if total_items:
            emit(
                event_callback,
                kind="log",
                level="info",
                message=f"К скачиванию: {total_items} файл(ов)",
            )
        elif message_text:
            emit(
                event_callback,
                kind="log",
                level="info",
                message="Медиа нет, сохраняю только текст сообщения",
            )

        for index, (item_message, media_kind, media) in enumerate(download_items, start=1):
            media_type, default_ext = detect_media_type(media_kind)
            emit(
                event_callback,
                kind="log",
                level="info",
                message=f"Файл {index}/{total_items}: {media_type}",
            )

            if hasattr(media, "file_name") and media.file_name:
                original_ext = os.path.splitext(media.file_name)[1]
                if original_ext:
                    default_ext = original_ext
                emit(
                    event_callback,
                    kind="log",
                    level="info",
                    message=f"Оригинальное имя файла: {media.file_name}",
                )

            file_path = build_target_file_path(
                message=item_message,
                media=media,
                default_ext=default_ext,
                download_dir=download_dir,
                custom_filename=custom_filename if total_items == 1 else None,
                used_file_paths=used_file_paths,
            )

            emit(
                event_callback,
                kind="log",
                level="info",
                message=f"Начинаю скачивание в {file_path}",
            )

            progress_callback = make_progress_callback(
                event_callback,
                base_percent=(index - 1) * 100 / total_items,
                percent_span=100 / total_items,
            )

            saved_path = await app.download_media(
                item_message,
                file_name=str(file_path),
                progress=progress_callback,
            )
            if not saved_path:
                raise DownloadError(f"Telegram не вернул путь сохраненного файла: {file_path}")

            actual_path = Path(saved_path)
            downloaded_paths.append(actual_path)
            saved_files.append(
                {
                    "file_path": str(actual_path),
                    "file_name": actual_path.name,
                    "kind": media_kind,
                }
            )
            emit(
                event_callback,
                kind="log",
                level="ok",
                message=f"Скачано: {actual_path.name}",
            )

        if message_text:
            text_file_path = build_text_file_path(
                message=message,
                download_dir=download_dir,
                custom_filename=custom_filename if total_items <= 1 else None,
                paired_media_path=(
                    downloaded_paths[0] if total_items == 1 and downloaded_paths else None
                ),
                used_file_paths=used_file_paths,
            )
            emit(
                event_callback,
                kind="log",
                level="info",
                message=f"Сохраняю текст сообщения в {text_file_path.name}",
            )
            write_message_text(message_text, text_file_path)
            saved_files.append(
                {
                    "file_path": str(text_file_path),
                    "file_name": text_file_path.name,
                    "kind": "text",
                }
            )
            emit(
                event_callback,
                kind="log",
                level="ok",
                message=f"Текст сохранён: {text_file_path.name}",
            )

    emit(event_callback, kind="progress", percent=100.0)

    first_file = saved_files[0]
    emit(
        event_callback,
        kind="log",
        level="ok",
        message=f"Готово: сохранено {len(saved_files)} файл(ов) в {download_dir}",
    )

    return {
        "file_path": first_file["file_path"],
        "file_name": first_file["file_name"],
        "files": saved_files,
        "count": len(saved_files),
    }


async def collect_download_items(
    app: PyrogramClient,
    chat_id: int,
    message,
    event_callback: EventCallback | None,
) -> list[DownloadItem]:
    messages = [message]

    if getattr(message, "media_group_id", None):
        emit(
            event_callback,
            kind="log",
            level="info",
            message="Сообщение входит в группу медиа, забираю все элементы группы",
        )
        try:
            messages = await app.get_media_group(chat_id, message.id)
        except Exception as error:
            emit(
                event_callback,
                kind="log",
                level="info",
                message=f"Не удалось получить группу медиа: {type(error).__name__}",
            )
            messages = [message]

    items: list[DownloadItem] = []
    for candidate in sorted(messages, key=lambda item: item.id):
        media_info = get_downloadable_media(candidate)
        if media_info:
            media_kind, media = media_info
            items.append((candidate, media_kind, media))

    if len(messages) > 1:
        emit(
            event_callback,
            kind="log",
            level="info",
            message=f"В группе сообщений: {len(messages)}, медиафайлов: {len(items)}",
        )

    return items


async def fetch_message(
    app: PyrogramClient,
    chat_id: int,
    message_id: int,
    event_callback: EventCallback | None,
):
    attempts = [
        (chat_id, "с префиксом -100"),
        (int(str(chat_id).replace("-100", "")), "без префикса -100"),
        (-int(str(chat_id).replace("-", "")), "с минусом"),
    ]

    for attempt_id, description in attempts:
        try:
            emit(
                event_callback,
                kind="log",
                level="info",
                message=f"Попытка подключения к чату {attempt_id} ({description})",
            )
            message = await app.get_messages(attempt_id, message_id)
            emit(
                event_callback,
                kind="log",
                level="ok",
                message=f"Сообщение получено через ID {attempt_id}",
            )
            return message
        except Exception as error:
            emit(
                event_callback,
                kind="log",
                level="info",
                message=f"Не удалось через {attempt_id}: {type(error).__name__}",
            )

    raise DownloadError("Не удалось получить доступ к сообщению ни одним из способов.")


def get_downloadable_media(message) -> tuple[str, Any] | None:
    for media_kind in DOWNLOADABLE_MEDIA_KINDS:
        media = getattr(message, media_kind, None)
        if media is not None:
            return media_kind, media

    return None


def detect_media_type(media_kind: str) -> tuple[str, str]:
    return MEDIA_TYPE_DEFAULTS.get(media_kind, ("медиафайл", ""))


def build_target_file_path(
    message,
    media,
    default_ext: str,
    download_dir: Path,
    custom_filename: str | None,
    used_file_paths: set[str],
) -> Path:
    if custom_filename:
        file_name = custom_filename
        if not Path(file_name).suffix:
            file_name += default_ext
        return make_unique_file_path(download_dir / sanitize_file_name(file_name), used_file_paths)

    if getattr(media, "file_name", None):
        return make_unique_file_path(
            download_dir / sanitize_file_name(media.file_name),
            used_file_paths,
        )

    return make_unique_file_path(
        download_dir / sanitize_file_name(f"{message.chat.id}_{message.id}{default_ext}"),
        used_file_paths,
    )


def extract_message_text(message) -> str | None:
    text_obj = getattr(message, "caption", None) or getattr(message, "text", None)
    if not text_obj:
        return None

    # .markdown/.html у pyrogram рендерят entity, но падают, если entities is None
    # (бывает у текста без форматирования). Без entity форматировать нечего — берём plain.
    if getattr(text_obj, "entities", None):
        try:
            content = text_obj.markdown
        except Exception:
            content = str(text_obj)
    else:
        content = str(text_obj)

    content = content.strip()
    return content or None


def build_text_file_path(
    message,
    download_dir: Path,
    custom_filename: str | None,
    paired_media_path: Path | None,
    used_file_paths: set[str],
) -> Path:
    if paired_media_path is not None:
        return make_unique_file_path(
            paired_media_path.with_suffix(TEXT_FILE_EXT),
            used_file_paths,
        )

    if custom_filename:
        file_name = custom_filename
        if not Path(file_name).suffix:
            file_name += TEXT_FILE_EXT
        return make_unique_file_path(
            download_dir / sanitize_file_name(file_name),
            used_file_paths,
        )

    return make_unique_file_path(
        download_dir / sanitize_file_name(f"{message.chat.id}_{message.id}{TEXT_FILE_EXT}"),
        used_file_paths,
    )


def write_message_text(content: str, file_path: Path) -> None:
    text = content if content.endswith("\n") else content + "\n"
    file_path.write_text(text, encoding="utf-8")


def sanitize_file_name(file_name: str) -> str:
    clean_name = Path(file_name).name.strip()
    clean_name = "".join(
        "_" if char in WINDOWS_RESERVED_CHARS or ord(char) < 32 else char
        for char in clean_name
    ).rstrip(" .")

    if not clean_name:
        clean_name = "telegram-media"

    if Path(clean_name).stem.upper() in WINDOWS_RESERVED_NAMES:
        clean_name = f"_{clean_name}"

    return clean_name


def make_unique_file_path(file_path: Path, used_file_paths: set[str]) -> Path:
    candidate = file_path
    counter = 2

    while normalized_path_key(candidate) in used_file_paths or candidate.exists():
        candidate = file_path.with_name(f"{file_path.stem} ({counter}){file_path.suffix}")
        counter += 1

    used_file_paths.add(normalized_path_key(candidate))
    return candidate


def normalized_path_key(file_path: Path) -> str:
    return os.path.normcase(str(file_path.resolve()))


def make_progress_callback(
    event_callback: EventCallback | None,
    base_percent: float = 0.0,
    percent_span: float = 100.0,
):
    state = {"last_percent": -1.0}

    async def progress(current: int, total: int) -> None:
        if total <= 0:
            return

        percent = round(base_percent + current * percent_span / total, 1)
        if percent == state["last_percent"]:
            return

        state["last_percent"] = percent
        emit(
            event_callback,
            kind="progress",
            percent=percent,
            current=current,
            total=total,
        )

    return progress


def emit(event_callback: EventCallback | None, **payload) -> None:
    if event_callback:
        event_callback(payload)


def import_pyrogram_client() -> PyrogramClient:
    apply_windows_platform_workaround()

    from pyrogram import Client

    return Client


def get_pyrogram_system_version() -> str:
    if os.name == "nt":
        return f"Windows {get_windows_release()}"

    return f"{platform.system()} {platform.release()}"
