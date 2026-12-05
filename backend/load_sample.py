"""Load the offline desk and brief with `uv run python -m backend.load_sample`."""

import json
from pathlib import Path

from backend.models import Brief, Desk
from backend.storage import BriefStore, database_path

SAMPLE_FILE = Path(__file__).with_name("fixtures") / "sample_brief.json"


def load_sample(store: BriefStore) -> Brief:
    sample = json.loads(SAMPLE_FILE.read_text(encoding="utf-8"))
    desk = Desk.model_validate(sample["desk"])
    brief = Brief.model_validate(sample["brief"])
    if brief.desk_id != desk.id:
        raise ValueError("The sample brief must belong to the sample desk")
    store.save_desk(desk)
    store.save_brief(brief)
    return brief


if __name__ == "__main__":
    path = database_path()
    brief = load_sample(BriefStore(path))
    print(f"Loaded {brief.id} into {path}. Read /desks/{brief.desk_id}/brief")
