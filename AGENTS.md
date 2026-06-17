# AGENTS.md — Telegram Locked Media Downloader

Инструкции для AI-агентов по этому репозиторию. Читать до любых правок.

## Что это

Локальное **кроссплатформенное desktop-приложение** (Windows + Ubuntu/Linux) для скачивания медиа и текста из приватных/закрытых каналов и групп Telegram, **включая каналы с защитой контента** (`has_protected_content`). Работает от имени пользовательского аккаунта через MTProto.

Не бот, не сервер, не веб-приложение. Один пользователь, одна машина, локальная сессия.

## Стек

- **Python 3.x** (venv в `venv/`)
- **Pyrogram** + **tgcrypto** — MTProto-клиент
- **pywebview** — нативное окно, UI на HTML/JS внутри. Backend: WebView2 (Windows) / WebKitGTK (Linux)
- **PyInstaller** — сборка onefile: `.exe` (`src/windows/build.ps1`) / ELF (`src/ubuntu/build.sh`)
- **Кроссплатформенно**: единое ядро в `tg_downloader/`, платформенное — в пакетах `src/windows/` и `src/ubuntu/`, выбор в рантайме через `tg_downloader/platform_runtime.py`.

## Структура

```
src/                      общее ядро, UI, assets, точки входа
  app.py                  точка входа GUI (pywebview + js_api)
  dl.py                   CLI fallback + первичная авторизация
  tg-downloader.html      весь фронтенд (UI + JS-логика)
  assets/fonts/           шрифты Geist
  run_with_platform_workaround.py   раннер модулей с патчем (для build)
  sitecustomize.py        авто-применение патча при старте интерпретатора
  tg_downloader/          ядро (пакет, кроссплатформенное)
    __init__.py           публичный фасад
    config.py             AppConfig, парсинг .env и settings.json
    downloader.py         вся логика скачивания (async ядро)
    platform_runtime.py   диспетчер: выбирает windows/ или ubuntu/ по os.name
    platform_compat.py    обратно-совместимый шим над platform_runtime
    runtime.py            резолв путей source vs frozen
  windows/                Windows-специфичный пакет + скрипты
    platform_support.py   monkey-patch platform.*, sanitize, system_version
    build.ps1 run.ps1 requirements.txt
  ubuntu/                 Linux-специфичный пакет + скрипты
    platform_support.py   no-op patch, POSIX sanitize, system_version
    build.sh run.sh install-deps.sh requirements.txt
```

Платформенные пакеты `windows`/`ubuntu` — top-level (импортируются как `from windows import ...`), т.к. `src/` на `sys.path` и в source-, и в frozen-режиме.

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
- Имена файлов санируются платформенно (`platform_runtime.sanitize_file_name` → `windows`/`ubuntu`): Windows — строгие правила NTFS (`<>:"/\|?*`, имена `CON/PRN/...`), Linux — POSIX (запрещён только `/` и управляющие). Коллизии разводятся через `make_unique_file_path`.

## Запуск (разработка)

```powershell
# Windows GUI (без консоли)
.\src\windows\run.ps1                          # либо .\venv\Scripts\pythonw.exe .\src\app.py
.\venv\Scripts\python.exe .\src\app.py         # с stdout/stderr для отладки
```

```bash
# Linux GUI
./src/ubuntu/run.sh                            # либо ./venv/bin/python src/app.py

# CLI fallback (обе ОС)
python src/dl.py "https://t.me/c/2436145883/51"
```

Зависимости: `pip install -r src/windows/requirements.txt` (Windows) или `pip install -r src/ubuntu/requirements.txt` (Linux, перед этим `./src/ubuntu/install-deps.sh`).

## Сборка

```powershell
.\src\windows\build.ps1     # Windows → dist\tg-downloader.exe
```
```bash
./src/ubuntu/build.sh       # Linux → dist/tg-downloader (ELF)
```

PyInstaller onefile. Кладёт в `dist/` бинарь, плюс копирует `.env`/`settings.json`/`*.session` из корня. Сборка идёт через `run_with_platform_workaround.py`, иначе PyInstaller-процесс падает на тех же platform-вызовах (см. ниже). Оба пакета (`windows`, `ubuntu`) подтягиваются через `--hidden-import`, чтобы диспетчер находил нужный в frozen-режиме.

## CRITICAL: platform workaround

Реализация патча — в `windows/platform_support.py` (`apply_platform_workaround`); `ubuntu/platform_support.py` даёт no-op. Выбор делает `tg_downloader/platform_runtime.py`, а `platform_compat.py` остался тонким обратно-совместимым шимом (`apply_windows_platform_workaround`).

Патч переопределяет `platform.system/release/version/win32_ver/machine/processor/uname` на чтение из `sys.getwindowsversion()` и env. Причина: в `--windowed` frozen-сборке под Windows без консоли стандартные `platform.*` вызовы (дёргающие subprocess) падают, и `pyrogram` не стартует.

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
