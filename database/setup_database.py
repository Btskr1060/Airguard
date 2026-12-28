"""Create AirGuard's database and tables using credentials from the project .env."""

from pathlib import Path
import os
import sys

import mysql.connector
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def main() -> int:
    password = os.environ.get("AIRGUARD_DB_PASSWORD", "")
    if not password or password == "PASTE_YOUR_MYSQL_PASSWORD_HERE":
        print("Set AIRGUARD_DB_PASSWORD in the project .env file, then run this script again.")
        return 2

    config = {
        "host": os.environ.get("AIRGUARD_DB_HOST", "127.0.0.1"),
        "port": int(os.environ.get("AIRGUARD_DB_PORT", "3306")),
        "user": os.environ.get("AIRGUARD_DB_USER", "root"),
        "password": password,
        "connection_timeout": 8,
    }
    schema_path = ROOT / "database" / "schema.sql"
    # The supplied schema uses ordinary semicolon-terminated DDL and no stored routines.
    sql_lines = []
    for line in schema_path.read_text(encoding="utf-8").splitlines():
        if not line.lstrip().startswith("--"):
            sql_lines.append(line)
    statements = [part.strip() for part in "\n".join(sql_lines).split(";") if part.strip()]

    try:
        conn = mysql.connector.connect(**config)
        cursor = conn.cursor()
        for statement in statements:
            cursor.execute(statement)
        conn.commit()
        cursor.close()
        conn.close()
    except mysql.connector.Error as exc:
        print(f"Database setup failed: {exc}")
        return 1

    print("Created database 'airguard' and its four tables from database/schema.sql.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
