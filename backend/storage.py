"""SQLite persistence for approved desks and completed brief snapshots."""

import sqlite3
from contextlib import closing
from datetime import UTC
from pathlib import Path

from backend.models import Brief, BriefKind, Desk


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
