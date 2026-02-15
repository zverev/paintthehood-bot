import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    bot_token: str
    webhook_url: str
    webhook_path: str
    webhook_host: str
    webhook_port: int
    webhook_secret: str
    pg_url: str
    min_interval_seconds: int
    coord_precision: int
    routes_list_limit: int



def _get_env_str(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None or not value.strip():
        raise RuntimeError(f"{name} is required")
    return value


def _get_env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as error:
        raise RuntimeError(f"{name} must be an integer") from error


def load_settings() -> Settings:
    webhook_url = _get_env_str("WEBHOOK_URL").rstrip("/")
    webhook_path = os.getenv("WEBHOOK_PATH", "/webhook")
    if not webhook_path.startswith("/"):
        webhook_path = f"/{webhook_path}"

    return Settings(
        bot_token=_get_env_str("BOT_TOKEN"),
        webhook_url=webhook_url,
        webhook_path=webhook_path,
        webhook_host=os.getenv("WEBHOOK_HOST", "127.0.0.1"),
        webhook_port=_get_env_int("WEBHOOK_PORT", 8080),
        webhook_secret=os.getenv("WEBHOOK_SECRET", "change_me"),
        pg_url=_get_env_str("PG_URL"),
        min_interval_seconds=_get_env_int("MIN_INTERVAL_SECONDS", 5),
        coord_precision=_get_env_int("COORD_PRECISION", 6),
        routes_list_limit=_get_env_int("ROUTES_LIST_LIMIT", 10),
    )
