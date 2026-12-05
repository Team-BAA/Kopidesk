"""Run the daily pipeline for an approved desk: python -m backend.daily_run DESK_ID."""

import argparse
from datetime import datetime
from uuid import uuid4

from backend import ingestion
from backend.storage import BriefStore, database_path


def malaysia_now() -> datetime:
    return datetime.now(ingestion.MALAYSIA)


def run_daily(store: BriefStore, desk_id: str, run_at: datetime) -> ingestion.IngestionRun:
    desk = store.load_run_desk(desk_id)
    if desk is None:
        raise ValueError(f"No approved desk for {desk_id}.")
    sources = [ingestion.fetch_source(source, run_at) for source in desk.sources]
    run = ingestion.IngestionRun(id=str(uuid4()), desk_id=desk.id, run_at=run_at, sources=sources)
    store.save_ingestion_run(run)
    return run


def main(argv: list[str] | None = None) -> str:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desk_id")
    args = parser.parse_args(argv)
    try:
        run = run_daily(BriefStore(database_path()), args.desk_id, malaysia_now())
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    print(run.id)
    return run.id


if __name__ == "__main__":
    main()
