"""Tests for the SQLite annotation schema and versioned migrations."""

from __future__ import annotations

import contextlib
import functools
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from elliottlens.labeling.database import MIGRATION_VERSION, migrate_database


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


def test_concurrent_first_open_migrates_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two openers of a new file: the version check and the table creation are one transaction.

    Each opener waits for the other right before ``CREATE TABLE counts``, so a check made
    outside the write lock lets both through and one fails with "table counts already exists"
    (seen in CI: parallel pytest workers importing ``elliottlens.api``). With the lock the
    second opener never gets there; the first one's wait times out and it goes on.
    """
    database_path = tmp_path / "labels.sqlite3"
    both_creating = threading.Barrier(2)
    creators: list[int] = []

    class WaitingConnection(sqlite3.Connection):
        def execute(self, sql: str, *args: Any) -> sqlite3.Cursor:
            if "CREATE TABLE counts" in sql:
                creators.append(threading.get_ident())
                with contextlib.suppress(threading.BrokenBarrierError):
                    both_creating.wait(timeout=1.0)
            return super().execute(sql, *args)

    monkeypatch.setattr(
        sqlite3, "connect", functools.partial(sqlite3.connect, factory=WaitingConnection)
    )
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(migrate_database, database_path) for _ in range(2)]
        errors = [str(error) for f in futures if (error := f.exception()) is not None]
    monkeypatch.undo()

    assert errors == []
    assert len(creators) == 1
    with sqlite3.connect(database_path) as connection:
        versions = connection.execute("SELECT version FROM schema_migrations").fetchall()
    assert versions == [(MIGRATION_VERSION,)]
