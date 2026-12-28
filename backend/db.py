"""Small MySQL connection helper used by request handlers."""

import mysql.connector
from flask import current_app
from mysql.connector import Error


class DatabaseUnavailable(RuntimeError):
    pass


def get_connection():
    cfg = current_app.config
    try:
        return mysql.connector.connect(
            host=cfg["MYSQL_HOST"], port=cfg["MYSQL_PORT"],
            database=cfg["MYSQL_DATABASE"], user=cfg["MYSQL_USER"],
            password=cfg["MYSQL_PASSWORD"], connection_timeout=5,
        )
    except Error as exc:
        raise DatabaseUnavailable from exc
