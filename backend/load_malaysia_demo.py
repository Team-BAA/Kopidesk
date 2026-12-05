"""Install a saved Malaysia evidence brief, or prepare a model-checked edition before the demo."""

import argparse
import asyncio
import json
from pathlib import Path
from urllib.parse import urlencode

from backend import anchor_audio, claim_checker
from backend.models import Brief, Desk
from backend.storage import BriefStore, database_path

PACK = Path(__file__).resolve().parents[1] / "docs/demo/malaysia-cross-check/edition.json"


def read_pack() -> tuple[Desk, Brief]:
    data = json.loads(PACK.read_text(encoding="utf-8"))
    return Desk.model_validate(data["desk"]), Brief.model_validate(data["brief"])


async def prepare(store: BriefStore, *, live: bool = False) -> Brief:
    desk, edition = read_pack()
    checked_id = edition.id + "-checked"
    checked = store.load_brief(desk.id, checked_id)
    if not live:
        return checked or store.seed_sample(desk, edition)

    if checked is None:
        for story in edition.stories:
            # Recheck the exact published wording, preserving every source in the story.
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
            "Prepared from six articles published 20 November–4 December 2026. KopiDesk’s production checker "
            "assessed every claim against both articles and applied its citation and number checks. "
            "Each pair covers the same underlying disclosure. Feed health was not measured for this edition."
        )
        checked = store.seed_sample(desk, Brief.model_validate(edition.model_dump()))
    # The audio cache also lets a failed speech request resume without paying to recheck the text.
    await anchor_audio.generate_audio(store, checked, "exec60")
    saved = store.load_brief(desk.id, checked_id)
    if saved is None:
        raise RuntimeError("The prepared edition could not be read back from the database.")
    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-live", action="store_true",
                        help="Before rehearsal, check the frozen passages and record the executive audio using OpenAI.")
    args = parser.parse_args()
    path = database_path()
    brief = asyncio.run(prepare(BriefStore(path), live=args.prepare_live))
    query = urlencode({"desk": brief.desk_id, "brief": brief.id})
    print(f"Loaded {len(brief.stories)} stories into {path}. Open the app at /?{query}")


if __name__ == "__main__":
    main()
