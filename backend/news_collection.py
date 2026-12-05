"""Explicit presenter action for running the approved desk's seven-day edition."""

import asyncio
import logging
import sqlite3
from contextlib import closing
from datetime import timedelta
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel

from backend import daily_run
from backend.storage import BriefStore

router = APIRouter(prefix="/desks/{desk_id}/collection", tags=["News collection"])
logger = logging.getLogger(__name__)
HEARTBEAT_SECONDS = 15
LEASE_SECONDS = 120


class CollectionStatus(BaseModel):
    state: Literal["idle", "running", "complete", "failed"] = "idle"
    message: str = ""
    brief_id: str | None = None


class CollectionRequest(BaseModel):
    lookback_days: Literal[7]


def status(store: BriefStore, desk_id: str) -> CollectionStatus:
    with closing(store._connect()) as db:
        row = db.execute("""SELECT state, message, brief_id, unixepoch() - heartbeat
                            FROM news_collections WHERE desk_id=?""", (desk_id,)).fetchone()
    if row is None:
        return CollectionStatus()
    state, message, brief_id, age = row
    if state == "running" and age >= LEASE_SECONDS:
        state, message = "failed", "Collection was interrupted. You can start another run."
    return CollectionStatus(state=state, message=message, brief_id=brief_id)


async def collect(store: BriefStore, desk_id: str, token: str, lookback_days: int) -> None:
    def update(state: str, message: str, brief_id: str | None = None) -> None:
        with closing(store._connect()) as db, db:
            changed = db.execute("""UPDATE news_collections SET state=?, message=?,
                brief_id=coalesce(?, brief_id), heartbeat=unixepoch() WHERE desk_id=? AND token=?""",
                (state, message, brief_id, desk_id, token)).rowcount
        if not changed:
            raise RuntimeError("Collection ownership changed.")

    def progress(message: str, brief_id: str | None) -> None:
        update("running", message, brief_id)

    at = daily_run.malaysia_now()
    task = asyncio.create_task(asyncio.to_thread(
        daily_run.run_daily, store, desk_id, at, window_start=at - timedelta(days=lookback_days), on_progress=progress))
    try:
        while True:
            done, _ = await asyncio.wait({task}, timeout=HEARTBEAT_SECONDS)
            if done:
                break
            try:
                with closing(store._connect()) as db, db:
                    db.execute("UPDATE news_collections SET heartbeat=unixepoch() WHERE desk_id=? AND token=?",
                               (desk_id, token))
            except sqlite3.OperationalError:
                logger.warning("Could not renew collection heartbeat for desk %s", desk_id)
        run = task.result()
    except Exception:
        logger.exception("News collection failed for desk %s", desk_id)
        current = status(store, desk_id)
        message = ("The brief was saved, but audio recording failed." if current.brief_id
                   else "Collection failed. Check the server log and retry.")
        update("failed", message)
    else:
        update("complete", "Your brief is ready.", run.id)


@router.get("")
def collection_status(desk_id: str, request: Request) -> CollectionStatus:
    return status(request.app.state.brief_store, desk_id)


@router.post("", status_code=202)
def start_collection(desk_id: str, options: CollectionRequest, request: Request,
                     background: BackgroundTasks) -> CollectionStatus:
    store = request.app.state.brief_store
    if store.load_run_desk(desk_id) is None:
        raise HTTPException(404, "Approve this desk before collecting news.")
    token = str(uuid4())
    with closing(store._connect()) as db, db:
        started = db.execute("""INSERT INTO news_collections VALUES (?, ?, 'running', ?, NULL, unixepoch())
            ON CONFLICT(desk_id) DO UPDATE SET token=excluded.token, state=excluded.state,
            message=excluded.message, brief_id=NULL, heartbeat=excluded.heartbeat
            WHERE state != 'running' OR heartbeat <= unixepoch() - ?""",
            (desk_id, token, "Collecting news from the past seven days…", LEASE_SECONDS)).rowcount
    if started:
        background.add_task(collect, store, desk_id, token, options.lookback_days)
    return status(store, desk_id)
