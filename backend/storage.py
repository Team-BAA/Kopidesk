"""SQLite persistence for approved desks and completed brief snapshots."""

import os
import sqlite3
from contextlib import closing
from datetime import UTC
from pathlib import Path

from backend.models import Brief, BriefKind, Desk


def database_path() -> Path:
    return Path(os.environ.get("KOPIDESK_DB", "kopidesk.sqlite3"))


class BriefStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        with closing(self._connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS desks (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS briefs (
                    desk_id TEXT NOT NULL REFERENCES desks(id),
                    kind TEXT NOT NULL,
                    id TEXT NOT NULL,
                    run_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (desk_id, kind, id)
                );
                CREATE INDEX IF NOT EXISTS briefs_latest
                    ON briefs(desk_id, kind, run_at DESC);
                CREATE TABLE IF NOT EXISTS demo_selection (
                    desk_id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL CHECK (kind IN ('outage_test', 'planted_error_test')),
                    id TEXT NOT NULL,
                    FOREIGN KEY (desk_id, kind, id) REFERENCES briefs(desk_id, kind, id)
                );
            """)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def save_desk(self, desk: Desk) -> None:
        payload = desk.model_dump_json()
        desk = Desk.model_validate_json(payload)
        with closing(self._connect()) as db, db:
            db.execute("""
                INSERT INTO desks(id, payload) VALUES (?, ?)
                ON CONFLICT(id) DO UPDATE SET payload = excluded.payload
            """, (desk.id, payload))

    def load_desk(self, desk_id: str) -> Desk | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT payload FROM desks WHERE id = ?", (desk_id,)).fetchone()
        return Desk.model_validate_json(row[0]) if row else None

    def save_brief(self, brief: Brief) -> None:
        # Revalidate the snapshot in case a caller edited a nested list after construction.
        payload = brief.model_dump_json()
        brief = Brief.model_validate_json(payload)
        run_at = brief.run_at.astimezone(UTC).isoformat(timespec="microseconds")
        with closing(self._connect()) as db, db:
            db.execute("""
                INSERT INTO briefs(desk_id, kind, id, run_at, payload) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(desk_id, kind, id) DO UPDATE SET
                    run_at = excluded.run_at, payload = excluded.payload
            """, (brief.desk_id, brief.kind, brief.id, run_at, payload))

    def load_brief(self, desk_id: str, brief_id: str, kind: BriefKind = "normal") -> Brief | None:
        with closing(self._connect()) as db:
            row = db.execute("""
                SELECT payload FROM briefs WHERE desk_id = ? AND kind = ? AND id = ?
            """, (desk_id, kind, brief_id)).fetchone()
        return Brief.model_validate_json(row[0]) if row else None

    def latest_brief(self, desk_id: str, kind: BriefKind = "normal") -> Brief | None:
        with closing(self._connect()) as db:
            row = db.execute("""
                SELECT payload FROM briefs WHERE desk_id = ? AND kind = ?
                ORDER BY run_at DESC, rowid DESC LIMIT 1
            """, (desk_id, kind)).fetchone()
        return Brief.model_validate_json(row[0]) if row else None

    def select_demo_brief(self, desk_id: str, kind: BriefKind, brief_id: str) -> None:
        """Display this stored demo run until the desk is reset."""
        with closing(self._connect()) as db, db:
            db.execute("""
                INSERT INTO demo_selection(desk_id, kind, id) VALUES (?, ?, ?)
                ON CONFLICT(desk_id) DO UPDATE SET kind = excluded.kind, id = excluded.id
            """, (desk_id, kind, brief_id))

    def reset_selection(self, desk_id: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM demo_selection WHERE desk_id = ?", (desk_id,))

    def current_brief(self, desk_id: str) -> Brief | None:
        with closing(self._connect()) as db:
            payload, = db.execute("""
                SELECT COALESCE(
                    (SELECT b.payload FROM demo_selection s
                     JOIN briefs b USING (desk_id, kind, id) WHERE s.desk_id = ?),
                    (SELECT payload FROM briefs WHERE desk_id = ? AND kind = 'normal'
                     ORDER BY run_at DESC, rowid DESC LIMIT 1)
                )
            """, (desk_id, desk_id)).fetchone()
        return Brief.model_validate_json(payload) if payload is not None else None
