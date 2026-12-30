"""Application settings loaded from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))


class Config:
    SECRET_KEY = os.environ.get("AIRGUARD_SECRET_KEY", "development-only-change-me")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("AIRGUARD_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8
    DB_HOST = os.environ.get("AIRGUARD_DB_HOST", "127.0.0.1")
    DB_PORT = int(os.environ.get("AIRGUARD_DB_PORT", "5432"))
    DB_NAME = os.environ.get("AIRGUARD_DB_NAME", "airguard")
    DB_USER = os.environ.get("AIRGUARD_DB_USER", "postgres")
    DB_PASSWORD = os.environ.get("AIRGUARD_DB_PASSWORD", "")
    OPENAQ_API_KEY = os.environ.get("AIRGUARD_OPENAQ_API_KEY", "")
    UPLOAD_FOLDER = os.environ.get("AIRGUARD_UPLOAD_FOLDER", str(Path(__file__).resolve().parent / "uploads"))
    OPENAQ_LOCATIONS = os.environ.get("AIRGUARD_OPENAQ_LOCATIONS", "")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
