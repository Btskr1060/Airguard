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
    MYSQL_HOST = os.environ.get("AIRGUARD_DB_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.environ.get("AIRGUARD_DB_PORT", "3306"))
    MYSQL_DATABASE = os.environ.get("AIRGUARD_DB_NAME", "airguard")
    MYSQL_USER = os.environ.get("AIRGUARD_DB_USER", "root")
    MYSQL_PASSWORD = os.environ.get("AIRGUARD_DB_PASSWORD", "")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
