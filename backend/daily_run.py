"""Run the daily pipeline for an approved desk: python -m backend.daily_run DESK_ID."""

import argparse
import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import uuid4

from backend import anchor_audio, ingestion, quote_glosses, repair, run_metrics, selection, source_health, thread_matching, timelines, web_search, writer
from backend.models import Thread
from backend.storage import BriefStore, database_path


def malaysia_now() -> datetime:
    return datetime.now(ingestion.MALAYSIA)


def run_daily(store: BriefStore, desk_id: str, run_at: datetime, *,
              outage_source_id: str | None = None, window_start: datetime | None = None,
              on_progress: Callable[[str, str | None], None] = lambda *_: None) -> ingestion.IngestionRun:
    desk = store.load_run_desk(desk_id)
    if desk is None:
        raise ValueError(f"No approved desk for {desk_id}.")
    if outage_source_id is not None and all(s.id != outage_source_id for s in desk.sources):
        raise ValueError("Outage source is absent from the approved desk.")
    run = ingestion.IngestionRun(id=str(uuid4()), desk_id=desk.id, run_at=run_at,
                                 sources=[], window_start=window_start)

    async def process_stories() -> None:
        if desk.watchlist:
            await web_search.fill_gaps(desk, run)
        await source_health.record_health(desk, run)
        store.save_ingestion_run(run)
        on_progress("Selecting and grouping stories…", None)
        prior = store.recent_source_health(desk_id, run_at, source_health.UNDERPERFORMING_RUNS - 1)
        weights = {row.source_id: source_health.UNDERPERFORMING_WEIGHT
                   for row in (prior[0] if prior else []) if row.underperforming}
        try:
            selected = await selection.select_articles(desk, run, source_weights=weights)
        except Exception as exc:
            exc.add_note(f"Article selection failed. Ingested evidence is saved under run {run.id}.")
            raise
        store.save_article_selection(run.id, selected)
        history, previous = store.thread_history(desk_id, run_at) if selected.stories else ({}, {})
        for pin in desk.pinned_stories:
            history.setdefault(pin.id, Thread(id=pin.id, title=pin.note, story_ids=[], events=[]))
        try:
            matches = await thread_matching.match_stories(
                run, selected, history, previous, frozenset(desk.pinned_thread_ids)
            )
        except Exception as exc:
            exc.add_note(f"Thread matching failed. Selected articles are saved under run {run.id}.")
            raise
        store.save_thread_matches(run, matches)
        try:
            threads, _ = store.thread_history(desk_id, run_at) if matches.stories else ({}, {})
            on_progress("Writing the brief…", None)
            brief = await writer.write_brief(desk, run, selected, matches, threads)
        except Exception as exc:
            exc.add_note(f"Brief writing failed. Evidence, selection and thread matches are saved under run {run.id}.")
            raise

        try:
            store.save_writer_edition(brief)
            on_progress("Checking claims against the sources…", None)
            brief = await repair.check_brief(brief)
            brief.source_health, brief.coverage_footer = writer.coverage(run, selected, brief.stories)
            flagged = set(weights)
            if outage_source_id is None:
                flagged = source_health.underperforming_sources([brief.source_health, *prior])
            for row in brief.source_health:
                row.underperforming = row.source_id in flagged
            await timelines.update_pinned_timelines(brief, desk.pinned_thread_ids)
            if outage_source_id is not None:
                brief.kind = "outage_test"
            await quote_glosses.add_glosses(brief)
            on_progress("Saving the checked brief…", None)
            store.save_brief(brief)
        except Exception as exc:
            exc.add_note(f"Brief publication failed. Evidence and thread matches are saved under run {run.id}.")
            raise
        if outage_source_id is None and brief.stories and anchor_audio.has_checked_content(brief):
            for preset in anchor_audio.AUDIO_PRESETS:
                edition = {"anchor": "news anchor edition", "exec60": "executive edition", "podcast": "podcast"}[preset]
                on_progress(f"Recording the {edition}…", brief.id)
                await anchor_audio.generate_audio(store, brief, preset, prepare_voices=True)

    with run_metrics.measure() as meter:
        completed = False
        try:
            for source in desk.sources:
                result = (ingestion.simulate_outage(source) if source.id == outage_source_id
                          else ingestion.fetch_source(source, run_at, window_start))
                run.sources.append(result)
            asyncio.run(process_stories())
            completed = True
        finally:
            run.run_metrics = meter.snapshot(completed)
            store.finish_ingestion_run(run, "outage_test" if outage_source_id else "normal")
    return run


def main(argv: list[str] | None = None) -> str:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desk_id")
    parser.add_argument("--lookback-days", type=int, help="Use this many days for feeds and news searches.")
    args = parser.parse_args(argv)
    at = malaysia_now()
    if args.lookback_days is not None and args.lookback_days < 1:
        parser.error("--lookback-days must be positive")
    since = at - timedelta(days=args.lookback_days) if args.lookback_days else None
    try:
        run = run_daily(BriefStore(database_path()), args.desk_id, at, window_start=since)
    except ValueError as exc:
        raise SystemExit("\n".join([str(exc), *getattr(exc, "__notes__", [])])) from exc
    print(run.id)
    return run.id


if __name__ == "__main__":
    main()
