"""Konfigurasi aplikasi, dibaca dari file .env"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _find_service_account() -> Path:
    custom = os.getenv("SERVICE_ACCOUNT_FILE", "").strip()
    if custom:
        return Path(custom)
    candidates = [
        BASE_DIR / "service-account.json",
        BASE_DIR.parent / "notification_sender" / "service-account.json",
    ]
    return next((p for p in candidates if p.exists()), candidates[0])


class Config:
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "kampus_notif")

    ADMIN_API_KEY = os.getenv("ADMIN_API_KEY", "")

    SERVICE_ACCOUNT_FILE = _find_service_account()

    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "5000"))
