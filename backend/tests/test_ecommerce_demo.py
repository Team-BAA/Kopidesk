from backend.load_ecommerce import install
from backend.load_sample import load_sample
from backend.storage import BriefStore


def test_replaying_frozen_desk_preserves_primary_selection_and_existing_edits(tmp_path):
    path = tmp_path / "demo.sqlite3"
    store = BriefStore(path)
    primary = load_sample(store)
    outage = primary.model_copy(update={"kind": "outage_test"})
    store.save_brief(outage)
    store.select_demo_brief(primary.desk_id, outage.kind, outage.id)

    install(path)
    first, second = store.desks_with_briefs()
    assert first.id == primary.desk_id
    desk = store.load_run_desk(second.id)
    edition = store.latest_brief(desk.id)
    assert edition.stories and all(story.checked_claim_count for story in edition.stories)
    assert set(edition.audio) == {"anchor", "exec60", "podcast"}
    for recording in edition.audio.values():
        digest = recording.file.split("/")[-1].removesuffix(".wav")
        assert store.read_anchor_wav(digest).startswith(b"RIFF")

    desk.name = "Presenter's saved name"
    store.save_desk(desk)
    install(path)
    assert store.load_run_desk(desk.id) == desk
    assert store.current_brief(primary.desk_id) == outage
    assert store.latest_brief(desk.id) == edition
