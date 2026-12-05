"""Plant one numeric error in a copy of a stored writer draft."""

import hashlib
import re
from collections import Counter
from uuid import uuid4

from agents import AgentsException
from fastapi import APIRouter, HTTPException, Request
from openai import OpenAIError
from pydantic import StrictBool

from backend import quote_glosses, repair
from backend.claim_figures import figures
from backend.models import Brief, Record, Story, claim_strength

router = APIRouter(tags=["Demo controls"])


class PlantSwitch(Record):
    enabled: StrictBool


def snapshot_id(normal: Brief, *, stored_fields_only: bool = False) -> str:
    payload = normal.model_dump_json(
        exclude={"audio", "quote_glosses", "run_metrics"}, exclude_unset=stored_fields_only,
    ).encode()
    return "plant-" + hashlib.sha256(payload).hexdigest()


def change_number(text: str, source_figures: set[tuple]) -> str | None:
    original = Counter(key for key, _ in figures(text))
    for number in re.finditer(r"[0-9]+(?:[,.][0-9]+)*", text):
        pos = number.end() - 1
        for step in range(1, 10):
            replacement = str((int(text[pos]) + step) % 10)
            changed = text[:pos] + replacement + text[pos + 1:]
            updated = Counter(key for key, _ in figures(changed))
            old, new = original - updated, updated - original
            if (old.total() == new.total() == 1 and old.keys() <= source_figures
                    and new.keys().isdisjoint(source_figures)):
                return changed
    return None


def choose_claim(normal: Brief, drafts: Brief) -> tuple[int, Story, str, str]:
    originals = {s.id: s for s in drafts.stories}
    for index, published in enumerate(normal.stories):
        original = originals.get(published.id)
        if original is None or len(original.claims) != len(original.draft.claims):
            continue
        articles = {a.id: a for a in published.articles}
        approved = {c.id: c for c in published.claims if claim_strength(c, articles)[1]}
        for pos, (claim, draft) in enumerate(zip(original.claims, original.draft.claims, strict=True)):
            if claim.id not in approved or approved[claim.id].text != draft.text:
                continue
            available = {key for a in original.articles
                         for s in a.sentences for key, _ in figures(s.text, cited=True)}
            changed = change_number(draft.text, available)
            if changed and all(c.text != changed for c in original.draft.claims):
                copy = original.model_copy(deep=True)
                copy.draft.claims[pos].text = changed
                return index, copy, claim.id, changed
    raise HTTPException(409, "No verified numeric draft claim is available for this test.")


async def build_snapshot(normal: Brief, drafts: Brief) -> Brief:
    index, draft, claim_id, changed = choose_claim(normal, drafts)
    try:
        repaired, corrections = await repair.check_one_story(draft)
    except (AgentsException, OpenAIError) as exc:
        raise HTTPException(503, "Checker or repairer unavailable for the planted-error test.") from exc
    final = next((c for c in repaired.claims if c.id == claim_id), None)
    planted = next((c for c in corrections if c.story_id == draft.id and c.before == changed), None)
    articles = {a.id: a for a in repaired.articles}
    if (final is None or not claim_strength(final, articles)[1] or planted is None
            or planted.after != final.text or planted.after == changed
            or not any(e.verdict == "contradicted" and e.quote_check_passed and not e.number_check_passed
                       for e in planted.evidence)):
        raise HTTPException(409, "The planted number did not produce a verified repair.")
    original = next(c.text for c in normal.stories[index].claims if c.id == claim_id)
    expected = Counter(key for key, _ in figures(original))
    wrong = Counter(key for key, _ in figures(changed))
    fixed = Counter(key for key, _ in figures(final.text))
    if not (expected - wrong <= fixed) or (wrong - expected).keys() & fixed.keys():
        raise HTTPException(409, "The repair did not restore the original figure.")
    demo = normal.model_copy(deep=True)
    demo.id = snapshot_id(normal)
    demo.kind = "planted_error_test"
    demo.run_metrics = None  # The copied normal edition has a different run cost.
    published = normal.stories[index]
    repaired.thread_id = published.thread_id
    repaired.timeline_event_count = published.timeline_event_count
    repaired.status = published.status
    repaired.updated_since = published.updated_since
    demo.stories[index] = repaired
    existing = {(c.story_id, c.before, c.after) for c in normal.corrections}
    for correction in corrections:
        if correction is planted:
            demo.corrections.append(correction.model_copy(update={"planted": True}))
        elif (correction.story_id, correction.before, correction.after) not in existing:
            demo.corrections.append(correction)
    demo.audio = {}
    await quote_glosses.add_glosses(demo)
    return Brief.model_validate(demo.model_dump())


@router.put("/desks/{desk_id}/demo/plant-an-error")
async def toggle(desk_id: str, switch: PlantSwitch, request: Request) -> Brief:
    store = request.app.state.brief_store
    normal = store.latest_brief(desk_id)
    if normal is None:
        raise HTTPException(404, "No normal brief for this desk.")
    if not switch.enabled:
        store.disable_planted_error(desk_id)
        return store.current_brief(desk_id)

    token = str(uuid4())
    if not store.begin_planted_error(desk_id, token):
        raise HTTPException(409, "Reset the outage test before planting an error.")
    try:
        demo = store.load_brief(desk_id, snapshot_id(normal), "planted_error_test")
        if demo is None:
            # Older frozen editions were hashed before new optional fields acquired defaults.
            stored_id = snapshot_id(normal, stored_fields_only=True)
            demo = store.load_brief(desk_id, stored_id, "planted_error_test")
        if demo is None:
            drafts = store.load_writer_edition(desk_id, normal.id) or normal
            demo = await build_snapshot(normal, drafts)
        if not store.finish_planted_error(normal, demo, token):
            raise HTTPException(409, "The brief or demo selection changed during the test.")
        return store.current_brief(desk_id)
    finally:
        store.cancel_planted_error(desk_id, token)
