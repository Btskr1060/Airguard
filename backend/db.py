"""PostgreSQL connection helper shared by request handlers (psycopg v3)."""

import psycopg
from psycopg.rows import dict_row
from flask import current_app

DatabaseError = psycopg.Error
UniqueViolation = psycopg.errors.UniqueViolation


class DatabaseUnavailable(RuntimeError):
    """Raised when the application cannot connect to PostgreSQL."""


def get_connection():
    cfg = current_app.config
    try:
        return DictConnection(
            host=cfg["DB_HOST"], port=cfg["DB_PORT"], dbname=cfg["DB_NAME"],
            user=cfg["DB_USER"], password=cfg["DB_PASSWORD"],
            connect_timeout=5,
        )
    except psycopg.Error as exc:
        raise DatabaseUnavailable from exc


class DictConnection:
    """psycopg v3 connection wrapper returning dict rows with a convenient execute method."""

    def __init__(self, **kwargs):
        self.raw = psycopg.connect(**kwargs, row_factory=dict_row)

    def execute(self, query, params=None):
        return self.raw.execute(query, params or ())

    def cursor(self):
        return self.raw.cursor(row_factory=dict_row)

    def commit(self):
        return self.raw.commit()

    def rollback(self):
        return self.raw.rollback()

    def close(self):
        return self.raw.close()
