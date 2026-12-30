"""Provision an AirGuard administrator using a password entered in the local terminal."""

from getpass import getpass
from pathlib import Path
import os
import re

import psycopg
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def main() -> int:
    name = input("Administrator name: ").strip()
    email = input("Administrator email: ").strip().lower()
    if not name or len(name) > 100 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 100:
        print("Enter a name (1–100 characters) and a valid email (up to 100 characters).")
        return 2
    password = getpass("Choose a password (at least 12 characters): ")
    confirm = getpass("Repeat password: ")
    if len(password) < 12 or len(password) > 128 or password != confirm:
        print("Passwords must match and be between 12 and 128 characters.")
        return 2
    try:
        with psycopg.connect(
            host=os.getenv("AIRGUARD_DB_HOST", "127.0.0.1"),
            port=int(os.getenv("AIRGUARD_DB_PORT", "5432")),
            dbname=os.getenv("AIRGUARD_DB_NAME", "airguard"),
            user=os.getenv("AIRGUARD_DB_USER", "postgres"),
            password=os.getenv("AIRGUARD_DB_PASSWORD", ""), connect_timeout=8,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, 'admin')",
                            (name, email, generate_password_hash(password)))
    except psycopg.errors.UniqueViolation:
        print("That email already exists. No account was changed.")
        return 1
    except psycopg.Error as exc:
        print(f"Could not create administrator: {exc}")
        return 1
    print("Administrator account created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
