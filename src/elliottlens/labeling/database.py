"""Versioned SQLite schema for count reviews and decisions."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

MIGRATION_VERSION = 1
DecisionValue = Literal["approve", "reject", "correct"]


@dataclass(frozen=True, slots=True)
class SavedDecision:
    """A review decision persisted for an analyzed count."""

    decision_id: int
    count_id: str
    decision: DecisionValue
    reason: str | None
    created_at: str


def migrate_database(database_path: str | Path) -> None:
    """Create or upgrade the SQLite database to the current schema version.

    Safe when several processes open the same new file at once: the version check and the table
    creation are one ``BEGIN IMMEDIATE`` transaction, so a second opener waits for the write
    lock and then sees the applied version.
    """
    path = str(database_path)
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL
            )
            """
        )
        applied_versions = {
            row[0] for row in connection.execute("SELECT version FROM schema_migrations")
        }
        if MIGRATION_VERSION in applied_versions:
            return

        applied_at = datetime.now(UTC).isoformat()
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


class SQLiteLabelStore:
    """Persist analyzed counts and human review decisions in SQLite."""

    def __init__(self, database_path: str | Path) -> None:
        self.database_path = str(database_path)
        migrate_database(self.database_path)

    def save_count(self, count_id: str, payload_json: str) -> None:
        """Store the count snapshot needed to retain its later review decision."""
        created_at = datetime.now(UTC).isoformat()
        with sqlite3.connect(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO counts (count_id, payload_json, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(count_id) DO UPDATE SET payload_json = excluded.payload_json
                """,
                (count_id, payload_json, created_at),
            )

    def record_decision(
        self, count_id: str, decision: DecisionValue, reason: str | None
    ) -> SavedDecision:
        """Append an approval, rejection, or correction decision for a saved count."""
        created_at = datetime.now(UTC).isoformat()
        with sqlite3.connect(self.database_path) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            cursor = connection.execute(
                """
                INSERT INTO decisions (count_id, decision, reason, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (count_id, decision, reason, created_at),
            )
            decision_id = cursor.lastrowid
        if decision_id is None:
            raise RuntimeError("SQLite did not return an ID for the saved decision")
        return SavedDecision(
            decision_id=decision_id,
            count_id=count_id,
            decision=decision,
            reason=reason,
            created_at=created_at,
        )


__all__ = [
    "MIGRATION_VERSION",
    "DecisionValue",
    "SQLiteLabelStore",
    "SavedDecision",
    "migrate_database",
]
