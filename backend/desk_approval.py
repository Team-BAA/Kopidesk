"""Human approval of a completed source scorecard."""

import re
from uuid import UUID, uuid5

from fastapi import APIRouter, Body, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt

from backend import desk_proposals
from backend.desk_proposals import Text
from backend.models import Desk, DeskSource, PinnedStory

router = APIRouter(tags=["Desk setup"])


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Text | None = None
    pinned_stories: list[Text] = Field(default_factory=list)
    demo_backup: bool = False
    javascript_source_indices: set[NonNegativeInt] = Field(default_factory=set)


def demo_story_notes() -> list[str]:
    """Read a bulleted or numbered list under 'Pinned stories' in the source notes."""
    try:
        lines = desk_proposals.CANDIDATES.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return []
    notes = []
    in_section = False
    for line in lines:
        if line.startswith("#"):
            if in_section:
                break
            in_section = line.lstrip("# ").strip().casefold() == "pinned stories"
        elif in_section:
            item = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+(.+)", line)
            if item:
                notes.append(item[1].strip())
            elif notes and line.startswith((" ", "\t")) and line.strip():
                notes[-1] += " " + line.strip()
    return notes


@router.post("/desks/drafts/{draft_id}/approve")
def approve_draft(draft_id: UUID, request: Request, approval: Approval = Body(
    openapi_examples={"ordinary": {"summary": "Approve with the draft's settings", "value": {}}},
)) -> Desk:
    draft = desk_proposals.load_draft(draft_id)
    candidates = draft.proposal.sources
    rows = {row.source_index: row for row in draft.scorecard}
    if len(draft.scorecard) != len(candidates) or rows.keys() != set(range(len(candidates))):
        raise HTTPException(409, "Finish vetting every source before approving this desk.")

    sources = []
    requested = set(approval.javascript_source_indices)
    for index, source in enumerate(candidates):
        row = rows[index]
        if row.reachable and row.verdict == "accept" and source.feed_address:
            sources.append(DeskSource(
                id=f"{draft_id}-{index}", name=source.name, url=source.site,
                feed_address=source.feed_address, language=source.language, source_type=source.type,
                article_extractor="crawl4ai" if index in requested else "trafilatura",
            ))
            requested.discard(index)
    if requested:
        raise HTTPException(422, "Select JavaScript rendering only for accepted feeds on this scorecard.")
    if not sources:
        raise HTTPException(409, "The desk needs at least one reachable, accepted feed.")

    notes = approval.pinned_stories
    if approval.demo_backup and not notes:
        notes = demo_story_notes()
        if not notes:
            raise HTTPException(409, "Supply pinned_stories from the reviewed demo notes, "
                                     "or add a Pinned stories list to docs/sources.md.")
    pins = [PinnedStory(id=str(uuid5(draft_id, note)), note=note) for note in dict.fromkeys(notes)]
    watch = draft.proposal.watchlist
    desk = Desk(
        **draft.request.model_dump(), id=str(draft_id), name=approval.name or draft.request.industry,
        sources=sources, watchlist=list(dict.fromkeys(watch.companies + watch.customers + watch.regulators)),
        signals=draft.proposal.signals, exclusions=draft.proposal.exclusions,
        pinned_stories=pins, pinned_thread_ids=[pin.id for pin in pins], status="approved",
    )
    try:
        return request.app.state.brief_store.approve_desk(desk, demo_backup=approval.demo_backup)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/desks/demo-backup")
def read_demo_backup(request: Request) -> Desk:
    desk = request.app.state.brief_store.load_demo_backup()
    if desk is None:
        raise HTTPException(404, "Approve a demo desk to create the backup.")
    return desk


@router.get("/desks/{desk_id}/approved")
def read_run_desk(desk_id: str, request: Request) -> Desk:
    desk = request.app.state.brief_store.load_run_desk(desk_id)
    if desk is None:
        raise HTTPException(404, "No approved desk for this run.")
    return desk
