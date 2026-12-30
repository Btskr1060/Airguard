"""Create the PostgreSQL database and apply schema.sql using local .env settings."""

from pathlib import Path
import os
import sys

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def statements_from_schema(path: Path) -> list[str]:
    """Split DDL statements on semicolons outside single-quoted SQL strings."""
    clean_lines = [line for line in path.read_text(encoding="utf-8").splitlines()
                   if not line.lstrip().startswith("--")]
    sql = "\n".join(clean_lines)
    statements, buf, in_single_quote = [], [], False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'":
            buf.append(ch)
            if in_single_quote and i + 1 < len(sql) and sql[i + 1] == "'":
                buf.append(sql[i + 1])
                i += 2
                continue
            in_single_quote = not in_single_quote
        elif ch == ";" and not in_single_quote:
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def main() -> int:
    password = os.getenv("AIRGUARD_DB_PASSWORD", "")
    if not password or password == "PASTE_YOUR_POSTGRES_PASSWORD_HERE":
        print("Set AIRGUARD_DB_PASSWORD in the project .env file, then run this script again.")
        return 2

    host = os.getenv("AIRGUARD_DB_HOST", "127.0.0.1")
    port = int(os.getenv("AIRGUARD_DB_PORT", "5432"))
    user = os.getenv("AIRGUARD_DB_USER", "postgres")
    database = os.getenv("AIRGUARD_DB_NAME", "airguard")
    config = {"host": host, "port": port, "user": user, "password": password, "connect_timeout": 8}

    try:
        # PostgreSQL cannot CREATE DATABASE inside a transaction. Autocommit is required here.
        if not database.replace("_", "a").isalnum() or database[0].isdigit():
            raise ValueError("AIRGUARD_DB_NAME must contain only letters, numbers, and underscores.")
        admin_conn = psycopg.connect(**config, dbname="postgres", autocommit=True)
        with admin_conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database,))
            exists = cur.fetchone()
            if not exists:
                cur.execute(f'CREATE DATABASE "{database}" ENCODING \'UTF8\'')
        admin_conn.close()

        with psycopg.connect(**config, dbname=database) as conn:
            with conn.cursor() as cur:
                for statement in statements_from_schema(ROOT / "database" / "schema.sql"):
                    cur.execute(statement)
    except (psycopg.Error, ValueError) as exc:
        print(f"Database setup failed: {exc}")
        return 1

    print(f"PostgreSQL database '{database}' and the four AirGuard tables are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
