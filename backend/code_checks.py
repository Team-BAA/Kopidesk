"""Apply deterministic checks to one model verdict against one article."""

from backend.claim_figures import figures
from backend.models import Article, Evidence


def apply_code_checks(claim: str, article: Article, raw: Evidence) -> Evidence:
    sentences = {s.number: s.text for s in article.sentences}
    citation_error = None
    if raw.article_id != article.id:
        citation_error = f"Cited article {raw.article_id} does not match {article.id}."
    elif not raw.sentence_numbers:
        citation_error = "No source sentences were cited."
    else:
        missing = sorted(set(raw.sentence_numbers) - sentences.keys())
        if missing:
            citation_error = f"Unknown sentence numbers in {article.id}: {missing}."
    if citation_error:
        return Evidence(article_id=article.id, sentence_numbers=[], verdict="not_in_source",
                        reason=citation_error, quote_check_passed=False, number_check_passed=False)

    # Parse each sentence separately so a unit or date cannot span two citations.
    cited = {key for n in raw.sentence_numbers for key, _ in figures(sentences[n], cited=True)}
    for key, wording in figures(claim):
        if key not in cited:
            return Evidence(article_id=article.id, sentence_numbers=raw.sentence_numbers,
                            verdict="contradicted", reason=f"No cited sentence contains {wording!r}.",
                            quote_check_passed=True, number_check_passed=False)
    return raw.model_copy(update={"quote_check_passed": True, "number_check_passed": True})
