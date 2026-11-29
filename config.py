
import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv_fallback(env_path: Path) -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv(env_path)
        return
    except ImportError:
        pass

    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(
            key.strip(),
            value.strip().strip('"').strip("'")
        )


_load_dotenv_fallback(BASE_DIR / ".env")


class Config:
    # Настройки Flask
    SECRET_KEY = os.environ.get(
        "SECRET_KEY", "dev-infomat-secret-key"
    )

    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))

    DEBUG = os.environ.get(
        "FLASK_DEBUG", "1"
    ).lower() in ("1", "true", "yes")

    # Настройки API
    API_BASE_URL = os.environ.get(
        "API_BASE_URL", "http://127.0.0.1:5001"
    ).rstrip("/")

    API_TOKEN = os.environ.get("API_TOKEN", "")

    API_TIMEOUT = int(
        os.environ.get("API_TIMEOUT", "10")
    )

    API_CONNECT_TIMEOUT = float(
        os.environ.get("API_CONNECT_TIMEOUT", "3")
    )

    API_READ_TIMEOUT = float(
        os.environ.get("API_READ_TIMEOUT", str(API_TIMEOUT))
    )

    SCHEDULE_SOURCE = os.environ.get(
        "SCHEDULE_SOURCE", "mock"
    )

    # Настройки логирования
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
