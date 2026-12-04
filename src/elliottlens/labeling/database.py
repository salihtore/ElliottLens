"""Versioned SQLite schema for count reviews and decisions."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

MIGRATION_VERSION = 1


def migrate_database(database_path: str | Path) -> None:
    """Create or upgrade the SQLite database to the current schema version."""
    path = str(database_path)
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL
            )
            """
        )
        connection.commit()

        applied_versions = {
            row[0] for row in connection.execute("SELECT version FROM schema_migrations")
        }
        if MIGRATION_VERSION in applied_versions:
            return

        applied_at = datetime.now(UTC).isoformat()
        with connection:
            connection.execute(
                """
                CREATE TABLE counts (
                    count_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE decisions (
                    decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    count_id TEXT NOT NULL REFERENCES counts(count_id) ON DELETE CASCADE,
                    decision TEXT NOT NULL CHECK (decision IN ('approve', 'reject', 'correct')),
                    reason TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (MIGRATION_VERSION, applied_at),
            )


__all__ = ["MIGRATION_VERSION", "migrate_database"]
