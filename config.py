
import os
from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


class Config:
    API_BASE_URL = os.getenv("API_BASE_URL", "").rstrip("/")
    API_TOKEN = os.getenv("API_TOKEN", "")

    API_CONNECT_TIMEOUT = float(
        os.getenv("API_CONNECT_TIMEOUT", "3")
    )

    API_READ_TIMEOUT = float(
        os.getenv("API_READ_TIMEOUT", "10")
    )
