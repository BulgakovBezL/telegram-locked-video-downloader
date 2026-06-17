# AGENTS.md — Telegram Locked Media Downloader

Инструкции для AI-агентов по этому репозиторию. Читать до любых правок.

## Что это

Локальное **Windows desktop-приложение** для скачивания медиа и текста из приватных/закрытых каналов и групп Telegram, **включая каналы с защитой контента** (`has_protected_content`). Работает от имени пользовательского аккаунта через MTProto.

Не бот, не сервер, не веб-приложение. Один пользователь, одна машина, локальная сессия.

## Стек

- **Python 3.13** (venv в `venv/`, см. `tgcrypto.cp313-win_amd64.pyd`)
- **Pyrogram** + **tgcrypto** — MTProto-клиент
- **pywebview** — нативное окно + WebView2, UI на HTML/JS внутри
- **PyInstaller** — сборка в onefile `.exe` (`src/build.ps1`)
- **Windows-only**. Нужен WebView2 Runtime. Кода под другие ОС нет.

## Структура

```
src/                      весь код, UI, assets, build-скрипт
  app.py                  точка входа GUI (pywebview + js_api)
  dl.py                   CLI fallback + первичная авторизация
  tg-downloader.html      весь фронтенд (UI + JS-логика)
  assets/fonts/           шрифты Geist
  build.ps1               сборка PyInstaller
  run_with_platform_workaround.py   раннер модулей с патчем (для build)
  sitecustomize.py        авто-применение патча при старте интерпретатора
  tg_downloader/          ядро (пакет)
    __init__.py           публичный фасад
    config.py             AppConfig, парсинг .env и settings.json
    downloader.py         вся логика скачивания (async ядро)
    platform_compat.py    CRITICAL: monkey-patch platform.* под Windows
    runtime.py            резолв путей source vs frozen
```

## Где лежат runtime-файлы (ВАЖНО)

`get_app_dir()` в `runtime.py` определяет «корень приложения»:

- **source-режим:** родитель `src/` = **корень репозитория**. То есть `.env`, `settings.json`, `my_session.session`, `downloads/` живут в **корне проекта, не в `src/`**.
- **frozen-режим** (`.exe`): рядом с исполняемым файлом (в `dist/`).

`get_resource_dir()` отдаёт `src/` (source) либо `sys._MEIPASS` (frozen) — там лежат `tg-downloader.html` и `assets/`.

## Архитектура

**GUI-поток (`app.py`):**
- `DesktopApi` — класс, проброшенный в JS как `js_api`. Методы (`start_download`, `select_folder`, `show_log_panel`, `persist_window_position` и т.д.) вызываются из JS.
- Окно frameless, фиксированной ширины 500px, два состояния высоты: collapsed 184 / expanded 332 (лог-панель).
- Скачивание идёт в **отдельном daemon-потоке** (`download_lock` защищает от параллельных запусков).
- Бэкенд шлёт события в UI через `window.evaluate_js("window.desktopApp.onBackendEvent({...})")`. Виды событий: `lifecycle`, `log`, `progress`, `result`.
- Позиция окна и папка загрузки персистятся в `settings.json` (есть проверка `is_position_visible`, чтобы окно не появилось за пределами экранов).

**Ядро (`tg_downloader/downloader.py`):**
- `download_media()` — синхронный фасад, внутри `asyncio.run(_download_media_async(...))`.
- Парсинг ссылок (`parse_link`): форматы `t.me/c/<id>/<msg>`, `t.me/c/<id>/<topic>/<msg>`, а также `<chat>_<msg>`. Канальный id приводится к `-100<id>`.
- chat_id перебирается в трёх вариантах (с `-100`, без префикса, с минусом) и в `get_dialogs()`, и в `get_messages()` — Telegram капризен к формату id.
- Поддержка медиа-групп (`get_media_group`), всех типов медиа из `DOWNLOADABLE_MEDIA_KINDS`.
- Текст сообщения сохраняется рядом как `.md` (рендер `pyrogram` markdown с защитой от падения на `entities is None`).
- Имена файлов санируются под Windows (`sanitize_file_name`: запретные символы и имена `CON/PRN/...`), коллизии разводятся через `make_unique_file_path`.

## Запуск (разработка)

```powershell
# GUI (без консоли)
.\venv\Scripts\pythonw.exe .\src\app.py

# GUI с stdout/stderr для отладки
.\venv\Scripts\python.exe .\src\app.py

# CLI fallback
.\venv\Scripts\python.exe .\src\dl.py "https://t.me/c/2436145883/51"
```

Зависимости: `pip install -r .\src\requirements.txt`.

## Сборка

```powershell
.\src\build.ps1
```

PyInstaller onefile/windowed. Кладёт в `dist/`: `tg-downloader.exe`, плюс копирует `.env`/`settings.json`/`*.session` из корня. Сборка идёт через `run_with_platform_workaround.py`, иначе PyInstaller-процесс падает на тех же platform-вызовах (см. ниже).

## CRITICAL: platform workaround

`platform_compat.py` патчит `platform.system/release/version/win32_ver/machine/processor/uname` на чтение из `sys.getwindowsversion()` и env. Причина: в `--windowed` frozen-сборке без консоли стандартные `platform.*` вызовы (дёргающие subprocess) падают, и `pyrogram` не стартует.

Патч применяется в **нескольких точках намеренно** — `app.py` (на старте), `downloader.py` (перед импортом `pyrogram`), `sitecustomize.py`, `run_with_platform_workaround.py`. Он идемпотентен (`_PATCHED`). **Не удалять и не «упрощать» дублирование** — каждая точка закрывает свой сценарий запуска (GUI / frozen / build / интерпретатор).

## Конвенции

- **Язык кода:** идентификаторы и коммиты — английский. Все пользовательские строки, сообщения, логи, комментарии и документация — **русский** (так уже по всему коду).
- `.env` парсится **самописно** (`load_env_file`, `utf-8-sig`), без `python-dotenv`. Не тащить лишние зависимости.
- Конфиг иммутабельный: `AppConfig` — `frozen` dataclass.
- Типизация строгая, `from __future__ import annotations` везде.

## Известные ограничения

- **GUI не делает первичную авторизацию.** Если нет `my_session.session`, первый вход — один раз через `dl.py` из CLI, дальше можно только GUI.
- Аккаунт должен состоять в канале/группе (скачивание идёт через диалоги пользователя).

## Секреты и что НЕ коммитить

Под `.gitignore` (и должны там оставаться): `.env`, `settings.json`, `*.session` / `*.session-journal`, `venv/`, `build/`, `dist/`, `__pycache__/`, `downloads/`, `*.log`.

- `.env` — `API_ID`, `API_HASH`, `SESSION_NAME`, `DEFAULT_DOWNLOAD_DIR`. Шаблон: `.env.example`.
- `settings.json` — `window_position`, `download_dir`. Шаблон: `settings.json.example`.
- `my_session.session` — Telegram-авторизация. **Это секрет уровня пароля, в репозиторий не должен попадать никогда.**
- `downloads/` — выходные файлы пользователя. В репозитории им не место.
