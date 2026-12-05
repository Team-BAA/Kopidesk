"""Prepare an outage snapshot before the demo: python -m backend.outage_demo DESK_ID SOURCE_ID."""

import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid4, uuid5

from fastapi import APIRouter, HTTPException, Request

from backend import daily_run, ingestion, source_health
from backend.models import Brief, Desk, DeskSource, Record, SourceHealth
from backend.storage import BriefStore, database_path


router = APIRouter(prefix="/desks/{desk_id}/demo", tags=["Demo controls"])


def snapshot_id(normal_id: str, source_id: str) -> str:
    return str(uuid5(NAMESPACE_URL, json.dumps(["outage_test", normal_id, source_id])))


def source_for(store: BriefStore, desk_id: str, source_id: str) -> tuple[Desk, DeskSource]:
    desk = store.load_run_desk(desk_id)
    if desk is None:
        raise HTTPException(404, "Approved desk not found.")
    for source in desk.sources:
        if source.id == source_id:
            return desk, source
    raise HTTPException(404, "Source is absent from this desk.")


def prepare(store: BriefStore, desk_id: str, source_id: str, at: datetime) -> Brief:
    _, source = source_for(store, desk_id, source_id)
    # Isolate simulation artifacts from normal ingestion, thread history and today's selection.
    with TemporaryDirectory() as folder:
        path = Path(folder) / "outage.db"
        store.copy_database(path)
        simulation = BriefStore(path)
        normal = simulation.latest_brief(desk_id)
        if normal is None:
            raise ValueError("Prepare the normal brief before its outage test.")
        prepared = simulation.load_brief(desk_id, snapshot_id(normal.id, source_id), "outage_test")
        if prepared:
            return prepared
        original = simulation.load_ingestion_run(normal.id)
        if original and original.window_start:
            at = original.run_at
        run = daily_run.run_daily(simulation, desk_id, at, outage_source_id=source_id,
                                  window_start=original.window_start if original else None)
        brief = simulation.load_brief(desk_id, run.id, "outage_test")
        if brief is None:
            raise ValueError("The outage run did not produce a brief.")
    brief.id = snapshot_id(normal.id, source_id)
    brief.coverage_footer = f"Simulated outage (test) for {source.name}. {brief.coverage_footer}"
    brief.audio = {}
    store.save_brief(brief)
    return brief


class PreparedOutage(Record):
    source_id: str
    name: str
    brief_id: str


@router.get("/outage-sources", summary="List playable outage snapshots for the presenter")
def outage_sources(desk_id: str, request: Request) -> list[PreparedOutage]:
    store = request.app.state.brief_store
    normal = store.latest_brief(desk_id)
    if normal is None:
        raise HTTPException(404, "No normal brief for this desk.")
    desk = store.load_run_desk(desk_id)
    if desk is None:
        return []
    saved = store.outage_snapshot_ids(desk_id)
    active = store.active_outage(desk_id)
    choices = []
    for source in desk.sources:
        brief_id = active[2] if active and active[0] == source.id else snapshot_id(normal.id, source.id)
        if brief_id in saved:
            choices.append(PreparedOutage(source_id=source.id, name=source.name, brief_id=brief_id))
    return choices


@router.post("/sources/{source_id}/outage", summary="Enable a simulated outage (test)")
def activate(desk_id: str, source_id: str, request: Request) -> Brief:
    store = request.app.state.brief_store
    source_for(store, desk_id, source_id)
    normal = store.latest_brief(desk_id)
    brief = normal and store.load_brief(desk_id, snapshot_id(normal.id, source_id), "outage_test")
    if brief is None:
        raise HTTPException(409, "Prepare this source's outage test for the current normal brief.")
    if not store.activate_outage(desk_id, source_id, brief.id, str(uuid4()), normal.id):
        raise HTTPException(409, "The normal brief changed. Select the outage test again.")
    return brief


@router.post("/sources/{source_id}/rerun", summary="Re-run the selected source's outage test")
async def rerun(desk_id: str, source_id: str, request: Request) -> SourceHealth:
    store = request.app.state.brief_store
    desk, source = source_for(store, desk_id, source_id)
    active = store.active_outage(desk_id)
    if not active or active[0] != source_id:
        raise HTTPException(409, "Enable the outage test for this source first.")
    one_source = desk.model_copy(update={"sources": [source]})
    run = ingestion.IngestionRun(id=str(uuid4()), desk_id=desk_id, run_at=daily_run.malaysia_now(),
                                 sources=[ingestion.simulate_outage(source)])
    await source_health.record_health(one_source, run)
    row, = run.source_health
    # A single-source simulation keeps the flag from the selected edition.
    snapshot = store.load_brief(desk_id, active[2], "outage_test")
    row.underperforming = any(s.source_id == source_id and s.underperforming for s in snapshot.source_health)
    if not store.save_outage_health(desk_id, active[1], row):
        raise HTTPException(409, "The demo selection changed during the source re-run.")
    return row


@router.post("/reset", summary="Reset all demo tests to the normal brief")
def reset(desk_id: str, request: Request) -> Brief:
    store = request.app.state.brief_store
    normal = store.latest_brief(desk_id)
    if normal is None:
        raise HTTPException(404, "No normal brief for this desk.")
    store.reset_selection(desk_id)
    return normal


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desk_id")
    parser.add_argument("source_id")
    parser.add_argument("--replacement", action="store_true", help="Pre-vet one replacement for the health panel.")
    args = parser.parse_args()
    store = BriefStore(database_path())
    brief = prepare(store, args.desk_id, args.source_id, daily_run.malaysia_now())
    if args.replacement:
        from backend.replacements import prepare_candidate
        asyncio.run(prepare_candidate(store, args.desk_id, args.source_id, brief))
    print(brief.id)


if __name__ == "__main__":
    main()
