"""SQLite database helpers for LightTrack – Smart Streetlight Reporting System."""

import sqlite3
from typing import Any, Iterable, Optional

from flask import current_app, g, has_app_context

from config import Config


def get_db_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Create a SQLite connection configured with row dict access and foreign keys."""
    if db_path:
        path = db_path
    elif has_app_context():
        path = current_app.config["DATABASE_PATH"]
    else:
        path = Config.DATABASE_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db() -> sqlite3.Connection:
    """Get or create a request-scoped SQLite connection."""
    if "db" not in g:
        g.db = get_db_connection()
    return g.db


def close_db(_exception: Optional[BaseException] = None) -> None:
    """Close the request-scoped SQLite connection if open."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query_all(query: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
    """Execute a SELECT query and return a list of dictionaries."""
    rows = get_db().execute(query, tuple(params)).fetchall()
    return [dict(row) for row in rows]


def query_one(query: str, params: Iterable[Any] = ()) -> Optional[dict[str, Any]]:
    """Execute a SELECT query and return a single dictionary or None."""
    row = get_db().execute(query, tuple(params)).fetchone()
    return dict(row) if row else None


def execute_write(query: str, params: Iterable[Any] = ()) -> int:
    """Execute an INSERT/UPDATE/DELETE query, commit, and return lastrowid."""
    conn = get_db()
    cursor = conn.execute(query, tuple(params))
    conn.commit()
    return cursor.lastrowid
