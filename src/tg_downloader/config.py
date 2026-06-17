from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json

from .runtime import get_app_dir


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class AppConfig:
    app_dir: Path
    env_path: Path
    settings_path: Path
    api_id: int | None
    api_hash: str | None
    session_base_path: Path
    default_download_dir: Path

    @property
    def session_file_path(self) -> Path:
        return self.session_base_path.with_suffix(".session")

    @property
    def is_configured(self) -> bool:
        return self.api_id is not None and bool(self.api_hash)

    def require_credentials(self) -> None:
        if not self.is_configured:
            raise ConfigError(
                f"Заполни API_ID и API_HASH в {self.env_path.name} рядом с приложением."
            )


def load_app_config() -> AppConfig:
    app_dir = get_app_dir()
    env_path = app_dir / ".env"
    settings_path = app_dir / "settings.json"
    env_values = load_env_file(env_path)
    settings = load_settings(settings_path)

    api_id_raw = env_values.get("API_ID")
    api_hash = env_values.get("API_HASH")

    if api_id_raw:
        try:
            api_id = int(api_id_raw)
        except ValueError as error:
            raise ConfigError("API_ID в .env должен быть целым числом.") from error
    else:
        api_id = None

    session_name = normalize_session_name(env_values.get("SESSION_NAME", "my_session"))
    session_base_path = resolve_local_path(app_dir, session_name)

    default_dir_value = (
        settings.get("download_dir")
        or env_values.get("DEFAULT_DOWNLOAD_DIR")
        or str(Path.home() / "Downloads")
    )
    default_download_dir = resolve_local_path(app_dir, default_dir_value)

    return AppConfig(
        app_dir=app_dir,
        env_path=env_path,
        settings_path=settings_path,
        api_id=api_id,
        api_hash=api_hash,
        session_base_path=session_base_path,
        default_download_dir=default_download_dir,
    )


def load_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}

    values: dict[str, str] = {}

    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')

        if key:
            values[key] = value

    return values


def load_settings(path: Path) -> dict:
    if not path.exists():
        return {}

    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ConfigError(f"settings.json поврежден: {error}") from error

    if not isinstance(content, dict):
        raise ConfigError("settings.json должен содержать JSON-объект.")

    return content


def save_settings(path: Path, settings: dict) -> None:
    path.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def resolve_local_path(app_dir: Path, raw_path: str) -> Path:
    candidate = Path(raw_path).expanduser()

    if candidate.is_absolute():
        return candidate.resolve()

    return (app_dir / candidate).resolve()


def normalize_session_name(value: str) -> str:
    session_name = value.strip() or "my_session"

    if session_name.endswith(".session"):
        session_name = session_name[: -len(".session")]

    return session_name
