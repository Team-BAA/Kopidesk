"""Install the narrated Malaysia evidence demo, or recheck its frozen source passages online."""

import argparse
import asyncio
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode

from backend import anchor_audio, claim_checker
from backend.models import AudioPreset, Brief, Desk
from backend.storage import BriefStore, database_path

DIRECTORY = Path(__file__).resolve().parents[1] / "docs/demo/malaysia-cross-check"
PACK = DIRECTORY / "ten-stories.json"
LEGACY = DIRECTORY / "edition.json"
DATABASE = DIRECTORY / "edition.sqlite3"


def read_pack(path: Path = PACK) -> tuple[Desk, Brief]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Desk.model_validate(data["desk"]), Brief.model_validate(data["brief"])


def install_audio(store: BriefStore, saved: Brief, source_id: str, presets: tuple[AudioPreset, ...]) -> Brief:
    missing = [preset for preset in presets if preset not in saved.audio
               or store.recording_file(Path(saved.audio[preset].file).stem) is None]
    if not missing:
        return saved
    # Open the distributed database read-only even when installing into another database.
    with closing(sqlite3.connect(DATABASE.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute(
            "SELECT payload FROM briefs WHERE desk_id=? AND kind=? AND id=?",
            (saved.desk_id, saved.kind, source_id),
        ).fetchone()
        if row is None:
            raise ValueError(f"Bundled edition {source_id} is missing from {DATABASE.name}.")
        source = Brief.model_validate_json(row[0])
        spoken = {"stories": {"__all__": {"id", "label", "headline", "summary", "why_it_matters", "disagreements"}}}
        if source.model_dump(include=spoken) != saved.model_dump(include=spoken):
            raise ValueError(f"The saved text for {saved.id} differs from the bundled narration.")
        for preset in missing:
            digest = Path(source.audio[preset].file).stem
            row = db.execute(
                "SELECT script, wav, duration FROM anchor_recordings WHERE snapshot_hash=?", (digest,)
            ).fetchone()
            if row is None:
                raise ValueError(f"The bundled {preset} recording for {source_id} is missing.")
            script, wav, duration = row
            segments = [anchor_audio.Segment.model_validate(s) for s in json.loads(script)]
            store.attach_audio(saved, preset, anchor_audio.Recording(segments, wav, duration))
    installed = store.load_brief(saved.desk_id, saved.id)
    if installed is None:
        raise RuntimeError(f"Could not read back the narrated edition {saved.id}.")
    return installed


async def prepare(store: BriefStore, *, live: bool = False) -> Brief:
    desk, edition = read_pack()
    base = store.seed_sample(desk, edition)
    # Support bookmarks and existing installations of the original three-story pack.
    legacy_desk, legacy = read_pack(LEGACY)
    install_audio(store, store.seed_sample(legacy_desk, legacy), legacy.id, ("exec60",))
    base = install_audio(store, base, edition.id, anchor_audio.AUDIO_PRESETS)

    checked_id = edition.id + "-checked"
    checked = store.load_brief(desk.id, checked_id)
    if not live:
        if checked and "exec60" in checked.audio:
            return install_audio(store, checked, edition.id, anchor_audio.AUDIO_PRESETS)
        return base

    if checked is None:
        for story in edition.stories:
            if [c.text for c in story.draft.claims] != [c.text for c in story.claims]:
                raise ValueError(f"{story.id}: draft and published wording differ.")
            results = await claim_checker.check_story(story.draft, story.articles)
            for claim, row in zip(story.claims, results, strict=True):
                if {e.article_id for e in row} != {a.id for a in story.articles} or not all(
                    e.verdict == "supported" and e.quote_check_passed and e.number_check_passed for e in row
                ):
                    raise ValueError(f"Could not reproduce full agreement for {claim.id}. Review the cited articles.")
                claim.evidence = row
        edition.id = checked_id
        edition.coverage_footer = (
            "Prepared retrospective from 20 publications dated 30 April–4 December 2026. KopiDesk’s production "
            "checker assessed every claim against both articles and applied its citation and number checks. "
            "Each pair covers the same underlying event or disclosure. Feed health was not measured."
        )
        checked = store.seed_sample(desk, Brief.model_validate(edition.model_dump()))
    await anchor_audio.generate_audio(store, checked, "exec60")
    saved = store.load_brief(desk.id, checked_id)
    if saved is None or "exec60" not in saved.audio:
        raise RuntimeError("The checked edition’s executive recording could not be read back.")
    return install_audio(store, saved, base.id, ("anchor", "podcast"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-live", action="store_true",
                        help="Before rehearsal, use OpenAI to check the passages and record new executive audio.")
    args = parser.parse_args()
    path = database_path()
    brief = asyncio.run(prepare(BriefStore(path), live=args.prepare_live))
    query = urlencode({"desk": brief.desk_id, "brief": brief.id})
    print(f"Loaded {len(brief.stories)} stories and {len(brief.audio)} audio presets into {path}. Open /?{query}")


if __name__ == "__main__":
    main()
