# Telegram Locked Media Downloader

Локальное desktop-приложение для скачивания медиафайлов из закрытых/приватных каналов и групп Telegram, включая каналы с защитой контента (`has_protected_content`).

Работает под **Windows** и **Ubuntu/Linux** из единой кодовой базы. Платформо-зависимые части вынесены в пакеты `src/windows/` и `src/ubuntu/`; нужный выбирается автоматически на старте.

## Структура

- `src/` — общее ядро (`tg_downloader/`), HTML, assets, точки входа
- `src/windows/` — Windows-специфичный код + скрипты (`build.ps1`, `run.ps1`, `requirements.txt`)
- `src/ubuntu/` — Linux-специфичный код + скрипты (`build.sh`, `run.sh`, `install-deps.sh`, `requirements.txt`)
- `dist/` — готовый бинарь и runtime-конфиги после сборки
- `.env` — `API_ID`, `API_HASH`, имя session-файла
- `settings.json` — пользовательские настройки
- `my_session.session` — Telegram session
- `downloads/` — скачанные файлы

## Требования

- Windows **или** Ubuntu/Linux
- Python 3.x
- Windows: WebView2 Runtime; Linux: WebKitGTK (ставит `src/ubuntu/install-deps.sh`)
- Telegram API credentials ([получить здесь](https://my.telegram.org/apps))

## Установка

### Windows

```powershell
cd E:\Develop\telegram-locked-video-downloader

python -m venv venv
.\venv\Scripts\Activate.ps1

pip install -r .\src\windows\requirements.txt
```

### Ubuntu/Linux

```bash
cd ~/telegram-locked-video-downloader

# Системные пакеты (WebKitGTK + сборочные инструменты)
./src/ubuntu/install-deps.sh

python3 -m venv venv
source venv/bin/activate

pip install -r src/ubuntu/requirements.txt
```

## Настройка `.env`

`.env` лежит в корне проекта, не в `src`:

```env
API_ID=12345678
API_HASH=your_api_hash_here
SESSION_NAME=my_session
DEFAULT_DOWNLOAD_DIR=downloads
```

Шаблон: `.env.example`.

## Запуск в разработке

### Windows

GUI (без консоли):

```powershell
.\src\windows\run.ps1
# либо напрямую: .\venv\Scripts\pythonw.exe .\src\app.py
```

Если нужен stderr/stdout:

```powershell
.\venv\Scripts\python.exe .\src\app.py
```

### Ubuntu/Linux

GUI:

```bash
./src/ubuntu/run.sh
# либо напрямую: ./venv/bin/python src/app.py
```

### CLI fallback (обе ОС)

```bash
python src/dl.py "https://t.me/c/2436145883/51"
```

## Первый вход в Telegram

GUI пока не делает первичную авторизацию.  
Если `my_session.session` ещё нет, один раз создай его через CLI:

```bash
# Windows: .\venv\Scripts\python.exe .\src\dl.py "..."
# Linux:   ./venv/bin/python src/dl.py "..."
python src/dl.py "https://t.me/c/1234567890/123"
```

После этого можно пользоваться только GUI.

## Сборка

Windows:

```powershell
.\src\windows\build.ps1
```

Ubuntu/Linux:

```bash
./src/ubuntu/build.sh
```

Результат:

- `dist/tg-downloader.exe` (Windows) или `dist/tg-downloader` (Linux, ELF)
- `dist/.env`
- `dist/settings.json`
- `dist/*.session`

То есть исходники живут в `src`, а build-артефакты и runtime-конфиги лежат уровнем выше.

## Использование GUI

1. Вставь ссылку на сообщение Telegram
2. Выбери папку загрузки
3. При желании укажи имя файла
4. Нажми `Скачать`

Папка и позиция окна сохраняются в `settings.json`.

### Что сохраняется

- Есть вложения — скачиваются файлы.
- У сообщения есть текст — он сохраняется рядом как `.md` (Markdown с форматированием: **жирный**, `code`, блоки ``` ``` ```, ссылки). Берётся текст именно того сообщения, на которое ведёт ссылка.
- Есть и текст, и вложение — сохраняется и то, и другое. Для одиночного вложения текст получает то же имя файла со сменой расширения на `.md`.
- Только текст без вложений — сохраняется один `.md`.

Имя `.md` без вложений: пользовательское имя файла, иначе `<chat_id>_<message_id>.md`.

## Troubleshooting

`Сессия Telegram не найдена`
Нужно один раз пройти первый вход через CLI.

`В этом сообщении нет ни медиафайлов, ни текста`
Ссылка ведёт на пустое или служебное сообщение.

`Чат не найден в диалогах`
Аккаунт не состоит в нужном канале/группе или ссылка неправильная.

`FloodWait`
Telegram ограничил частоту запросов. Нужно подождать.
