"""SQLite persistence for approved desks and completed brief snapshots."""

import hashlib
import json
import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from backend.models import ENGLISH_VOICES, AudioFile, AudioPreset, Brief, BriefKind, Desk, DeskSummary, EnglishVoice, SourceHealth, Thread

if TYPE_CHECKING:
    from backend.anchor_audio import Recording
    from backend.ingestion import IngestionRun
    from backend.selection import ArticleSelection
    from backend.thread_matching import RunMatches, StoryMatch


def database_path() -> Path:
    return Path(os.environ.get("KOPIDESK_DB", "kopidesk.sqlite3"))


class EmailRateLimit(ValueError):
    pass


class BriefStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        with closing(self._connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS desks (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS demo_desk_backups (
                    desk_id TEXT PRIMARY KEY REFERENCES desks(id),
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ingestion_runs (
                    id TEXT PRIMARY KEY,
                    desk_id TEXT NOT NULL REFERENCES desks(id),
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS news_collections (
                    desk_id TEXT PRIMARY KEY REFERENCES desks(id),
                    token TEXT NOT NULL, state TEXT NOT NULL, message TEXT NOT NULL,
                    brief_id TEXT, heartbeat INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS article_selections (
                    run_id TEXT PRIMARY KEY REFERENCES ingestion_runs(id),
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS thread_match_runs (
                    run_id TEXT PRIMARY KEY REFERENCES article_selections(run_id),
                    desk_id TEXT NOT NULL REFERENCES desks(id),
                    run_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS thread_history ON thread_match_runs(desk_id, run_at);
                CREATE TABLE IF NOT EXISTS pinned_backfills (
                    desk_id TEXT NOT NULL REFERENCES desks(id),
                    pin_id TEXT NOT NULL,
                    run_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (desk_id, pin_id)
                );
                CREATE TABLE IF NOT EXISTS writer_editions (
                    desk_id TEXT NOT NULL REFERENCES desks(id),
                    run_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (desk_id, run_id)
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
                CREATE TABLE IF NOT EXISTS anchor_recordings (
                    snapshot_hash TEXT PRIMARY KEY,
                    script TEXT NOT NULL,
                    wav BLOB NOT NULL,
                    duration REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS brief_translations (
                    edition_key TEXT PRIMARY KEY,
                    lines TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS replacement_cards (
                    desk_id TEXT NOT NULL REFERENCES desks(id),
                    scope TEXT NOT NULL, source_id TEXT NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY (desk_id, scope, source_id)
                );
                CREATE TABLE IF NOT EXISTS outage_sessions (
                    desk_id TEXT PRIMARY KEY REFERENCES desks(id),
                    source_id TEXT NOT NULL,
                    token TEXT NOT NULL,
                    brief_id TEXT NOT NULL,
                    original_sources TEXT NOT NULL,
                    health TEXT
                );
                CREATE TABLE IF NOT EXISTS demo_selection (
                    desk_id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL CHECK (kind IN ('outage_test', 'planted_error_test')),
                    id TEXT NOT NULL,
                    FOREIGN KEY (desk_id, kind, id) REFERENCES briefs(desk_id, kind, id)
                );
                CREATE TABLE IF NOT EXISTS plant_requests (
                    desk_id TEXT PRIMARY KEY REFERENCES desks(id),
                    token TEXT NOT NULL
                );
            """)
            with db:
                db.execute("BEGIN IMMEDIATE")
                columns = {row[1] for row in db.execute("PRAGMA table_info(email_attempts)")}
                legacy = columns and "language" not in columns
                if legacy:
                    db.execute("ALTER TABLE email_attempts RENAME TO english_email_attempts")
                db.execute("""CREATE TABLE IF NOT EXISTS email_attempts (
                    desk_id TEXT NOT NULL, kind TEXT NOT NULL, brief_id TEXT NOT NULL, recipient TEXT NOT NULL,
                    language TEXT NOT NULL, public_send_at INTEGER,
                    PRIMARY KEY (desk_id, kind, brief_id, recipient, language)
                )""")
                if legacy:
                    for desk, kind, brief, recipient in db.execute("SELECT * FROM english_email_attempts"):
                        local, at, domain = recipient.rpartition("@")
                        db.execute("INSERT OR IGNORE INTO email_attempts VALUES (?, ?, ?, ?, 'en', NULL)",
                                   (desk, kind, brief, local + at + domain.lower()))
                    db.execute("DROP TABLE english_email_attempts")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def copy_database(self, target: Path) -> None:
        with closing(self._connect()) as source, closing(sqlite3.connect(target)) as dest:
            source.backup(dest)

    def save_desk(self, desk: Desk) -> None:
        payload = desk.model_dump_json()
        desk = Desk.model_validate_json(payload)
        with closing(self._connect()) as db, db:
            db.execute("""
                INSERT INTO desks(id, payload) VALUES (?, ?)
                ON CONFLICT(id) DO UPDATE SET payload = excluded.payload
            """, (desk.id, payload))

    def desks_with_briefs(self) -> list[DeskSummary]:
        with closing(self._connect()) as db:
            rows = db.execute("""
                SELECT d.id, json_extract(d.payload, '$.name') AS name FROM desks d
                WHERE EXISTS (SELECT 1 FROM briefs b WHERE b.desk_id=d.id AND b.kind='normal')
                ORDER BY (SELECT bk.rowid FROM demo_desk_backups bk WHERE bk.desk_id=d.id) DESC, d.rowid
            """)
            return [DeskSummary(id=desk_id, name=name) for desk_id, name in rows]

    def load_desk(self, desk_id: str) -> Desk | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT payload FROM desks WHERE id = ?", (desk_id,)).fetchone()
        return Desk.model_validate_json(row[0]) if row else None

    def approve_desk(self, desk: Desk, *, demo_backup: bool) -> Desk:
        """Persist the first approval and optional demo snapshot atomically."""
        desk = Desk.model_validate_json(desk.model_dump_json())
        if desk.status != "approved":
            raise ValueError("Expected an approved desk")
        payload = desk.model_dump_json()
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT payload FROM desks WHERE id = ?", (desk.id,)).fetchone()
            if row is None:
                db.execute("INSERT INTO desks VALUES (?, ?)", (desk.id, payload))
            elif Desk.model_validate_json(row[0]) != desk:
                raise ValueError("A different configuration is already saved for this desk.")
            if demo_backup:
                db.execute("INSERT OR IGNORE INTO demo_desk_backups VALUES (?, ?)",
                           (desk.id, payload))
        return desk

    def load_run_desk(self, desk_id: str) -> Desk | None:
        """Entry point for the daily run. Only explicitly approved desks qualify."""
        desk = self.load_desk(desk_id)
        return desk if desk and desk.status == "approved" else None

    def save_ingestion_run(self, run: "IngestionRun") -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO ingestion_runs (id, desk_id, payload) VALUES (?, ?, ?)",
                       (run.id, run.desk_id, run.model_dump_json()))

    def finish_ingestion_run(self, run: "IngestionRun", kind: BriefKind) -> None:
        """Save final usage even on failure; update only the metadata of any published edition."""
        assert run.run_metrics is not None
        metrics = run.run_metrics.model_dump_json()
        with closing(self._connect()) as db, db:
            db.execute("""
                INSERT INTO ingestion_runs (id, desk_id, payload) VALUES (?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET payload = json_set(payload, '$.run_metrics', json(?))
            """, (run.id, run.desk_id, run.model_dump_json(), metrics))
            db.execute("""UPDATE briefs SET payload = json_set(payload, '$.run_metrics', json(?))
                          WHERE desk_id=? AND kind=? AND id=?""", (metrics, run.desk_id, kind, run.id))

    def load_ingestion_run(self, run_id: str) -> "IngestionRun | None":
        from backend.ingestion import IngestionRun

        with closing(self._connect()) as db:
            row = db.execute("SELECT payload FROM ingestion_runs WHERE id = ?", (run_id,)).fetchone()
        return IngestionRun.model_validate_json(row[0]) if row else None

    def save_article_selection(self, run_id: str, selection: "ArticleSelection") -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO article_selections (run_id, payload) VALUES (?, ?)",
                       (run_id, selection.model_dump_json()))

    def load_article_selection(self, run_id: str) -> "ArticleSelection | None":
        from backend.selection import ArticleSelection

        with closing(self._connect()) as db:
            row = db.execute("SELECT payload FROM article_selections WHERE run_id = ?",
                             (run_id,)).fetchone()
        return ArticleSelection.model_validate_json(row[0]) if row else None

    def save_thread_matches(self, run: "IngestionRun", matches: "RunMatches") -> None:
        timestamp = run.run_at.astimezone(UTC).isoformat(timespec="microseconds")
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO thread_match_runs VALUES (?, ?, ?, ?)",
                       (run.id, run.desk_id, timestamp, matches.model_dump_json()))

    def load_thread_matches(self, run_id: str) -> "RunMatches | None":
        from backend.thread_matching import RunMatches

        with closing(self._connect()) as db:
            row = db.execute("SELECT payload FROM thread_match_runs WHERE run_id = ?",
                             (run_id,)).fetchone()
        return RunMatches.model_validate_json(row[0]) if row else None

    def backfilled_pin_ids(self, desk_id: str) -> set[str]:
        with closing(self._connect()) as db:
            return {row[0] for row in db.execute(
                "SELECT pin_id FROM pinned_backfills WHERE desk_id = ?", (desk_id,))}

    def save_backfilled_thread(self, desk_id: str, at: datetime, thread: Thread) -> None:
        timestamp = at.astimezone(UTC).isoformat(timespec="microseconds")
        with closing(self._connect()) as db, db:
            db.execute("""
                INSERT INTO pinned_backfills VALUES (?, ?, ?, ?)
                ON CONFLICT(desk_id, pin_id) DO NOTHING
            """, (desk_id, thread.id, timestamp, thread.model_dump_json()))

    def thread_history(self, desk_id: str, through: datetime) -> tuple[dict[str, Thread], dict[str, "StoryMatch"]]:
        """Normal briefs and incremental matches available to this desk at run time."""
        from backend.thread_matching import RunMatches

        timestamp = through.astimezone(UTC).isoformat(timespec="microseconds")
        threads: dict[str, Thread] = {}
        previous = {}
        with closing(self._connect()) as db:
            rows = db.execute("""
                SELECT run_at, 2 AS entry_kind, rowid AS ordinal, json_extract(payload, '$.threads') FROM briefs
                WHERE desk_id = ? AND kind = 'normal' AND run_at <= ?
                UNION ALL
                SELECT run_at, 0 AS entry_kind, rowid AS ordinal, payload FROM pinned_backfills
                WHERE desk_id = ? AND run_at <= ?
                UNION ALL
                SELECT run_at, 1 AS entry_kind, rowid AS ordinal, payload FROM thread_match_runs
                WHERE desk_id = ? AND run_at <= ?
                ORDER BY run_at, entry_kind, ordinal
            """, (desk_id, timestamp, desk_id, timestamp, desk_id, timestamp))
            for _, entry_kind, _, payload in rows:
                if entry_kind == 0:
                    updates = [Thread.model_validate_json(payload)]
                elif entry_kind == 2:
                    updates = [Thread.model_validate(t) for t in json.loads(payload)]
                else:
                    matched = RunMatches.model_validate_json(payload)
                    previous.update((s.story_id, s) for s in matched.stories)
                    updates = matched.thread_updates
                for update in updates:
                    if update.id not in threads:
                        threads[update.id] = update
                        continue
                    thread = threads[update.id]
                    thread.title = update.title
                    thread.story_ids = list(dict.fromkeys([*thread.story_ids, *update.story_ids]))
                    if entry_kind == 2:
                        # A published snapshot can correct or remove an earlier event.
                        thread.events = update.events
                        continue
                    for event in update.events:
                        if event not in thread.events:
                            thread.events.append(event)
        return threads, previous

    def load_demo_backup(self) -> Desk | None:
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT payload FROM demo_desk_backups ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
        return Desk.model_validate_json(row[0]) if row else None

    def save_writer_edition(self, brief: Brief) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO writer_editions VALUES (?, ?, ?)",
                       (brief.desk_id, brief.id, brief.model_dump_json()))

    def load_writer_edition(self, desk_id: str, run_id: str) -> Brief | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT payload FROM writer_editions WHERE desk_id=? AND run_id=?",
                             (desk_id, run_id)).fetchone()
        return Brief.model_validate_json(row[0]) if row else None

    def seed_sample(self, desk: Desk, brief: Brief) -> Brief:
        """Install missing sample rows together and return the exact saved edition."""
        if brief.desk_id != desk.id:
            raise ValueError("The sample brief must belong to the sample desk")
        key = (desk.id, brief.kind, brief.id)
        run_at = brief.run_at.astimezone(UTC).isoformat(timespec="microseconds")
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO desks(id, payload) VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
                       (desk.id, desk.model_dump_json()))
            db.execute("""
                INSERT INTO briefs(desk_id, kind, id, run_at, payload) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(desk_id, kind, id) DO NOTHING
            """, (*key, run_at, brief.model_dump_json()))
            row = db.execute("SELECT payload FROM briefs WHERE desk_id=? AND kind=? AND id=?", key).fetchone()
            return Brief.model_validate_json(row[0])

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

    def attach_anchor(self, brief: Brief, recording: "Recording | None" = None) -> AudioFile | None:
        return self.attach_audio(brief, "anchor", recording)

    def attach_audio(self, brief: Brief, preset: AudioPreset, recording: "Recording | None" = None) -> AudioFile | None:
        """Reuse or publish a complete recording, preserving concurrent changes to other presets."""
        key = (brief.desk_id, brief.kind, brief.id)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT payload FROM briefs WHERE desk_id=? AND kind=? AND id=?", key).fetchone()
            current = Brief.model_validate_json(row[0]) if row else None
            snapshot = brief.model_dump(mode="json", exclude={"audio", "quote_glosses", "run_metrics"})
            if current is None or current.model_dump(mode="json", exclude={"audio", "quote_glosses", "run_metrics"}) != snapshot:
                raise ValueError("The stored brief changed. Reload it before recording.")
            # Preserve existing anchor URLs and SQLite rows from #48.
            # The count is derived from thread events and does not affect narration.
            # Omit it from the cache key so pre-count recordings remain reusable.
            for row in snapshot["source_health"]:
                row.pop("extractor", None)
            snapshot.pop("withheld_stories", None)
            for story in snapshot["stories"]:
                story.pop("timeline_event_count", None)
                for claim in story["claims"]:
                    claim.pop("label", None)
            cache_key = json.dumps(snapshot, sort_keys=True)
            if preset != "anchor":
                cache_key = preset + ":" + cache_key
            digest = hashlib.sha256(cache_key.encode()).hexdigest()
            if recording is not None:
                db.execute("INSERT OR IGNORE INTO anchor_recordings VALUES (?, ?, ?, ?)", (
                    digest, json.dumps([s.model_dump() for s in recording.segments], ensure_ascii=False),
                    recording.wav, recording.duration,
                ))
            row = db.execute("SELECT duration FROM anchor_recordings WHERE snapshot_hash=?", (digest,)).fetchone()
            if row is None:
                return None
            audio = AudioFile(file=f"/desks/audio/{digest}.wav", duration_seconds=row[0])
            if current.audio.get(preset) != audio:
                current.audio[preset] = audio
                db.execute("UPDATE briefs SET payload=? WHERE desk_id=? AND kind=? AND id=?",
                           (current.model_dump_json(), *key))
            return audio

    @staticmethod
    def voice_digest(original: str, voice: EnglishVoice) -> str:
        return hashlib.sha256(f"english-voice-v1/{original}/{voice}".encode()).hexdigest()

    def available_voices(self, original: str) -> dict[EnglishVoice, AudioFile]:
        choices = {self.voice_digest(original, voice): voice for voice in ENGLISH_VOICES}
        with closing(self._connect()) as db:
            rows = db.execute("SELECT snapshot_hash, duration FROM anchor_recordings WHERE snapshot_hash IN (?, ?)",
                              tuple(choices)).fetchall()
        return {choices[key]: AudioFile(file=f"/desks/audio/{key}.wav", duration_seconds=duration)
                for key, duration in rows}

    def recording_script(self, digest: str) -> str | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT script FROM anchor_recordings WHERE snapshot_hash=?", (digest,)).fetchone()
        return row[0] if row else None

    def save_recording(self, digest: str, script: str, wav: bytes, duration: float) -> AudioFile:
        with closing(self._connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO anchor_recordings VALUES (?, ?, ?, ?)", (digest, script, wav, duration))
            saved = db.execute("SELECT duration FROM anchor_recordings WHERE snapshot_hash=?", (digest,)).fetchone()
        return AudioFile(file=f"/desks/audio/{digest}.wav", duration_seconds=saved[0])

    def translated_lines(self, key: str, lines: dict[str, str] | None = None) -> dict[str, str] | None:
        with closing(self._connect()) as db, db:
            if lines is not None:
                db.execute("INSERT OR IGNORE INTO brief_translations VALUES (?, ?)",
                           (key, json.dumps(lines, ensure_ascii=False)))
            row = db.execute("SELECT lines FROM brief_translations WHERE edition_key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def recording_file(self, digest: str) -> AudioFile | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT duration FROM anchor_recordings WHERE snapshot_hash=?", (digest,)).fetchone()
        return AudioFile(file=f"/desks/audio/{digest}.wav", duration_seconds=row[0]) if row else None

    def read_anchor_wav(self, digest: str) -> bytes | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT wav FROM anchor_recordings WHERE snapshot_hash=?", (digest,)).fetchone()
        return row[0] if row else None

    def reserve_email(self, brief: Brief, recipient: str, language: str, public_send: bool) -> bool:
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if public_send and db.execute("""SELECT count(*) FROM email_attempts
                    WHERE public_send_at > unixepoch() - 3600""").fetchone()[0] >= 30:
                raise EmailRateLimit("The hourly email limit has been reached. Try again later.")
            row = db.execute("""INSERT OR IGNORE INTO email_attempts VALUES (?, ?, ?, ?, ?,
                CASE WHEN ? THEN unixepoch() END)""", (brief.desk_id, brief.kind, brief.id, recipient, language, public_send))
            return row.rowcount == 1

    def release_email(self, brief: Brief, recipient: str, language: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM email_attempts WHERE desk_id=? AND kind=? AND brief_id=? AND recipient=? AND language=?",
                       (brief.desk_id, brief.kind, brief.id, recipient, language))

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

    def recent_source_health(self, desk_id: str, run_at: datetime, limit: int) -> list[list[SourceHealth]]:
        """Read only the health rows from this desk's preceding completed normal runs."""
        with closing(self._connect()) as db:
            rows = db.execute("""
                SELECT json_extract(payload, '$.source_health') FROM briefs
                WHERE desk_id=? AND kind='normal' AND run_at <= ?
                ORDER BY run_at DESC, rowid DESC LIMIT ?
            """, (desk_id, run_at.astimezone(UTC).isoformat(timespec="microseconds"), limit)).fetchall()
        return [[SourceHealth.model_validate(row) for row in json.loads(payload)] for payload, in rows]

    def select_demo_brief(self, desk_id: str, kind: BriefKind, brief_id: str) -> None:
        """Display this stored demo run until the desk is reset."""
        with closing(self._connect()) as db, db:
            db.execute("""
                INSERT INTO demo_selection(desk_id, kind, id) VALUES (?, ?, ?)
                ON CONFLICT(desk_id) DO UPDATE SET kind = excluded.kind, id = excluded.id
            """, (desk_id, kind, brief_id))

    def activate_outage(self, desk_id: str, source_id: str, brief_id: str, token: str, normal_id: str) -> bool:
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            latest = db.execute("""
                SELECT id FROM briefs WHERE desk_id=? AND kind='normal'
                ORDER BY run_at DESC, rowid DESC LIMIT 1
            """, (desk_id,)).fetchone()
            if latest != (normal_id,):
                return False
            db.execute("""
                INSERT INTO outage_sessions(desk_id, source_id, token, brief_id, original_sources)
                SELECT id, ?, ?, ?, json_extract(payload, '$.sources') FROM desks WHERE id=?
                ON CONFLICT(desk_id) DO UPDATE SET source_id=excluded.source_id,
                    token=excluded.token, brief_id=excluded.brief_id, health=NULL
            """, (source_id, token, brief_id, desk_id))
            db.execute("""
                INSERT INTO demo_selection VALUES (?, 'outage_test', ?)
                ON CONFLICT(desk_id) DO UPDATE SET kind=excluded.kind, id=excluded.id
            """, (desk_id, brief_id))
            return True

    def outage_snapshot_ids(self, desk_id: str) -> set[str]:
        with closing(self._connect()) as db:
            return {row[0] for row in db.execute(
                "SELECT id FROM briefs WHERE desk_id=? AND kind='outage_test'", (desk_id,)
            )}

    def active_outage(self, desk_id: str) -> tuple[str, str, str, str | None] | None:
        with closing(self._connect()) as db:
            return db.execute("""
                SELECT source_id, token, brief_id, health FROM outage_sessions o
                JOIN demo_selection s ON s.desk_id=o.desk_id AND s.kind='outage_test' AND s.id=o.brief_id
                WHERE o.desk_id=?
            """, (desk_id,)).fetchone()

    def save_outage_health(self, desk_id: str, token: str, health: SourceHealth) -> bool:
        with closing(self._connect()) as db, db:
            changed = db.execute("""
                UPDATE outage_sessions SET health=? WHERE desk_id=? AND token=? AND EXISTS (
                    SELECT 1 FROM demo_selection s WHERE s.desk_id=outage_sessions.desk_id
                    AND s.kind='outage_test' AND s.id=outage_sessions.brief_id)
            """, (health.model_dump_json(), desk_id, token))
            return bool(changed.rowcount)

    def reset_selection(self, desk_id: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("""
                UPDATE desks SET payload=json_set(payload, '$.sources', json((
                    SELECT original_sources FROM outage_sessions WHERE desk_id=?)))
                WHERE id=? AND EXISTS (SELECT 1 FROM outage_sessions WHERE desk_id=?)
            """, (desk_id, desk_id, desk_id))
            db.execute("DELETE FROM replacement_cards WHERE desk_id=? AND scope IN "
                       "(SELECT token FROM outage_sessions WHERE desk_id=?)", (desk_id, desk_id))
            db.execute("DELETE FROM outage_sessions WHERE desk_id=?", (desk_id,))
            db.execute("DELETE FROM plant_requests WHERE desk_id = ?", (desk_id,))
            db.execute("DELETE FROM demo_selection WHERE desk_id = ?", (desk_id,))

    def begin_planted_error(self, desk_id: str, token: str) -> bool:
        with closing(self._connect()) as db, db:
            changed = db.execute("""
                INSERT OR REPLACE INTO plant_requests SELECT ?, ? WHERE NOT EXISTS (
                    SELECT 1 FROM demo_selection WHERE desk_id=? AND kind='outage_test'
                )
            """, (desk_id, token, desk_id))
            return changed.rowcount == 1

    def cancel_planted_error(self, desk_id: str, token: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM plant_requests WHERE desk_id=? AND token=?", (desk_id, token))

    def disable_planted_error(self, desk_id: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM plant_requests WHERE desk_id=?", (desk_id,))
            db.execute("DELETE FROM demo_selection WHERE desk_id=? AND kind='planted_error_test'", (desk_id,))

    def finish_planted_error(self, normal: Brief, demo: Brief, token: str) -> bool:
        """Publish a complete test only if its normal edition and enable request are current."""
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            active = db.execute("""
                SELECT token FROM plant_requests WHERE desk_id=? AND NOT EXISTS (
                    SELECT 1 FROM demo_selection WHERE desk_id=? AND kind='outage_test'
                )
            """, (normal.desk_id, normal.desk_id)).fetchone()
            latest = db.execute("""
                SELECT payload FROM briefs WHERE desk_id=? AND kind='normal'
                ORDER BY run_at DESC, rowid DESC LIMIT 1
            """, (normal.desk_id,)).fetchone()
            if active != (token,) or not latest or Brief.model_validate_json(latest[0]) != normal:
                return False
            db.execute("INSERT OR IGNORE INTO briefs(desk_id, kind, id, run_at, payload) VALUES (?,?,?,?,?)",
                       (normal.desk_id, demo.kind, demo.id, demo.run_at.astimezone(UTC).isoformat(
                           timespec="microseconds"), demo.model_dump_json()))
            db.execute("INSERT OR REPLACE INTO demo_selection VALUES (?, ?, ?)",
                       (normal.desk_id, demo.kind, demo.id))
            return True

    def current_brief(self, desk_id: str) -> Brief | None:
        with closing(self._connect()) as db:
            return self.read_current_brief(db, desk_id)

    @staticmethod
    def read_current_brief(db: sqlite3.Connection, desk_id: str) -> Brief | None:
        payload, health = db.execute("""
            SELECT COALESCE(
                (SELECT b.payload FROM demo_selection s
                 JOIN briefs b USING (desk_id, kind, id) WHERE s.desk_id = ?),
                (SELECT payload FROM briefs WHERE desk_id = ? AND kind = 'normal'
                 ORDER BY run_at DESC, rowid DESC LIMIT 1)
            ), (SELECT o.health FROM outage_sessions o JOIN demo_selection s
                ON s.desk_id=o.desk_id AND s.kind='outage_test' AND s.id=o.brief_id
                WHERE o.desk_id=?)
        """, (desk_id, desk_id, desk_id)).fetchone()
        if payload is None:
            return None
        brief = Brief.model_validate_json(payload)
        if health is not None:
            update = SourceHealth.model_validate_json(health)
            brief.source_health = [update if row.source_id == update.source_id else row
                                   for row in brief.source_health]
        return brief
