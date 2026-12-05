"""Add the frozen second desk to the presentation database, safe to run again."""

import sqlite3
from contextlib import closing
from pathlib import Path

from backend.storage import BriefStore, database_path


EDITION = Path(__file__).resolve().parents[1] / "docs/demo/sea-ecommerce/edition.sqlite3"


def install(target: Path) -> None:
    if target.resolve() == EDITION.resolve():
        raise ValueError("Choose a working database for KOPIDESK_DB.")
    source_uri = EDITION.resolve(strict=True).as_uri() + "?mode=ro"
    BriefStore(target)
    with closing(sqlite3.connect(target, uri=True)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("ATTACH DATABASE ? AS frozen", (source_uri,))
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            INSERT INTO main.desks (id, payload)
            SELECT id, payload FROM frozen.desks WHERE true
            ON CONFLICT(id) DO NOTHING
        """)
        db.execute("""
            INSERT INTO main.anchor_recordings (snapshot_hash, script, wav, duration)
            SELECT snapshot_hash, script, wav, duration FROM frozen.anchor_recordings WHERE true
            ON CONFLICT(snapshot_hash) DO NOTHING
        """)
        db.execute("""
            INSERT INTO main.briefs (desk_id, kind, id, run_at, payload)
            SELECT desk_id, kind, id, run_at, payload FROM frozen.briefs WHERE kind='normal'
            ON CONFLICT(desk_id, kind, id) DO NOTHING
        """)


if __name__ == "__main__":
    path = database_path()
    install(path)
    print(f"Southeast Asian e-commerce is available in {path}.")
