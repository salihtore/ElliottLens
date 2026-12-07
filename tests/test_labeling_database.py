"""Tests for the SQLite annotation schema and versioned migrations."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from elliottlens.labeling.database import migrate_database


def test_migration_creates_count_decision_reason_and_timestamp_schema(tmp_path: Path) -> None:
    database_path = tmp_path / "labels.sqlite3"

    migrate_database(database_path)

    with sqlite3.connect(database_path) as connection:
        count_columns = {row[1] for row in connection.execute("PRAGMA table_info(counts)")}
        decision_columns = {row[1] for row in connection.execute("PRAGMA table_info(decisions)")}
        migration = connection.execute(
            "SELECT version, applied_at FROM schema_migrations"
        ).fetchone()
        foreign_keys = connection.execute("PRAGMA foreign_key_list(decisions)").fetchall()

    assert {"count_id", "payload_json", "created_at"} <= count_columns
    assert {"decision_id", "count_id", "decision", "reason", "created_at"} <= decision_columns
    assert migration is not None and migration[0] == 1 and migration[1]
    assert any(key[2] == "counts" and key[3] == "count_id" for key in foreign_keys)


def test_running_migrations_more_than_once_is_safe(tmp_path: Path) -> None:
    database_path = tmp_path / "labels.sqlite3"

    migrate_database(database_path)
    migrate_database(database_path)

    with sqlite3.connect(database_path) as connection:
        versions = connection.execute("SELECT version FROM schema_migrations").fetchall()

    assert versions == [(1,)]
