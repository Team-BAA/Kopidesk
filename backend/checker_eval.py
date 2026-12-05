"""Replay the core checker cases offline, or explicitly record one live run."""

import argparse
import asyncio
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from backend.models import Article, Evidence, Record, Verdict

MODEL = "gpt-6.2-sol"
CORE_CASES = tuple(f"C{i:02}" for i in range(1, 11))
FIXTURES = Path(__file__).parent / "tests" / "fixtures"
RECORDING = FIXTURES / "checker_gpt-6.2-sol.json"


class Case(Record):
    id: str
    claim: str
    article: Article
    expected_verdict: Verdict
    expected_sentences: list[int]
    alternative_sentences: list[list[int]]

    def accepts_citations(self, numbers: list[int]) -> bool:
        cited = set(numbers)
        return any(cited == set(option) for option in [self.expected_sentences, *self.alternative_sentences])


def load_cases() -> list[Case]:
    data = json.loads((FIXTURES / "checker_core.json").read_text(encoding="utf-8"))
    cases = []
    for row in data["cases"]:
        passage = row["passage"]
        article = Article(
            id=passage, source_id=passage, outlet="Fictional test passage",
            url=f"https://example.invalid/{passage}", language="en",
            read_depth="full_text", source_type="primary", sentences=data["passages"][passage],
        )
        cases.append(Case(
            id=row["id"], claim=row["claim"], article=article,
            expected_verdict=row["expected_verdict"], expected_sentences=row["expected_sentences"],
            alternative_sentences=row.get("alternative_sentences", []),
        ))
    if tuple(c.id for c in cases) != CORE_CASES:
        raise ValueError("Expected the ten core cases C01 through C10, in order")
    return cases


def input_digest(cases: list[Case]) -> str:
    inputs = [c.model_dump(mode="json", include={"id", "claim", "article"}) for c in cases]
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def load_recording(cases: list[Case], path: Path = RECORDING) -> dict[str, Evidence]:
    if not path.is_file():
        raise ValueError("Awaiting the human-run checker recording. See docs/checker-cases.md.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["model"] != MODEL or data["input_digest"] != input_digest(cases):
        raise ValueError("Recording does not match the checker model and case inputs")
    if set(data["outputs"]) != set(CORE_CASES):
        raise ValueError("A recording must contain all ten case outputs")
    return {case_id: Evidence.model_validate(raw) for case_id, raw in data["outputs"].items()}


def matches_expected(case: Case, result: Evidence) -> bool:
    return (
        result.article_id == case.article.id
        and result.verdict == case.expected_verdict
        and case.accepts_citations(result.sentence_numbers)
        and (result.verdict != "supported" or (result.quote_check_passed and result.number_check_passed))
    )


def replay(cases: list[Case], outputs: dict[str, Evidence]) -> dict[str, bool]:
    from backend.code_checks import apply_code_checks  # supplied by #26

    results = {}
    for case in cases:
        raw = outputs[case.id].model_copy(update={
            "quote_check_passed": False, "number_check_passed": False,
        })
        cited_expected_passage = (
            raw.article_id == case.article.id
            and case.accepts_citations(raw.sentence_numbers)
        )
        checked = apply_code_checks(case.claim, case.article, raw)
        results[case.id] = cited_expected_passage and matches_expected(case, checked)
    return results


async def record(cases: list[Case]) -> None:
    from backend.code_checks import apply_code_checks  # preflight #26 before paid calls
    from backend.claim_checker import check_claim  # raw checker adapter supplied by #25

    outputs = {}
    for case in cases:
        raw = await check_claim(case.claim, case.article, model=MODEL)
        outputs[case.id] = raw.model_dump(
            mode="json", exclude={"quote_check_passed", "number_check_passed"},
        )
    data = {
        "model": MODEL, "recorded_at": datetime.now(UTC).isoformat(),
        "input_digest": input_digest(cases), "outputs": outputs,
    }
    # Keep the previous complete run if capture or serialization fails.
    contents = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    with NamedTemporaryFile(dir=FIXTURES, delete=False) as temporary:
        temp = Path(temporary.name)
    try:
        temp.write_text(contents, encoding="utf-8")
        load_recording(cases, temp)
        temp.replace(RECORDING)
    finally:
        temp.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="call the live checker and save its outputs")
    args = parser.parse_args()
    cases = load_cases()
    try:
        if args.record:
            asyncio.run(record(cases))
        results = replay(cases, load_recording(cases))
    except (ValueError, ModuleNotFoundError) as exc:
        parser.exit(2, f"Checker evaluation unavailable: {exc}\n")
    print(f"{MODEL} after code checks: {sum(results.values())}/{len(results)} core cases passed")
    for case_id, passed in results.items():
        if not passed:
            print(f"Failed: {case_id}")
    raise SystemExit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
