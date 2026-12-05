"""Offline cases from docs/checker-cases.md, plus citation and language boundaries."""

import pytest

from backend.code_checks import apply_code_checks
from backend.models import Article, Evidence, Verdict


def article(*sentences: str) -> Article:
    return Article(
        id="source-a", source_id="a", outlet="Test outlet", url="https://example.org/a",
        language="en", source_type="trade", read_depth="full_text",
        sentences=[{"number": i, "text": text} for i, text in enumerate(sentences, 1)],
    )


def model_verdict(numbers, verdict: Verdict = "supported", article_id="source-a"):
    # The caller may supply stale flags. The checker must compute both again.
    return Evidence(article_id=article_id, verdict=verdict, sentence_numbers=numbers,
                    reason="Model explanation.", quote_check_passed=True, number_check_passed=True)


@pytest.mark.parametrize(("claim", "source"), [
    ("The JHR2 project will cost about RM4.5bil.", "The project will cost about RM4.5 billion."),
    ("RM12bil (US$3 billion)", "RM12 billion (USD 3 billion)"),
    ("US$39.11 billion", "Nilai pasaran ialah AS$39.11 bilion."),
    ("RM1 billion", "RM1.0 bilion"),
    ("200MW", "200 MW"),
    ("8,542 MW with 0.7% vacancy", "8,542 Megawatt (MW) dan 0.7 peratus"),
    ("100%", "100 per cent"),
    ("Q3 2027", "the third quarter of 2027"),
    ("RM1.2 billion", "RM1.2 bilion"),
    ("RM1.2 million", "RM1.2 juta"),
    ("1.2 billion", "总投资达12亿。"),
    ("30,000", "新增3万个岗位。"),
    ("December 5", "项目于12月5日启动。"),
    ("5 December 2026", "于2026年12月5日启动。"),
    ("December 5, 2026", "pada 5 Disember 2026"),
    ("two new facilities", "dua pusat data baharu"),
    ("three campuses", "共有三个园区。"),
    ("December 5", "work starts on 5 Disember 2026"),
    ("in 2026", "项目将于2026年竣工。"),
    ("Q3 2027", "2027年第三季度"),
    ("the first half of 2026", "separuh pertama 2026 (1H2026)"),
    ("0.7%", "百分之零点七"),
    ("US$1.2 billion", "十二亿美元"),
    ("20 kW", "20千瓦"),
    ("20 kW", "二十千瓦"),
    ("one trillion", "一万亿"),
    ("in December", "pada bulan Disember"),
    ("RM3 per MWh", "RM3/MWh"),
    ("a million ringgit", "RM1 juta"),
    ("-RM1 million", "RM-1 juta"),
    ("105 MW", "one hundred and five megawatts"),
])
def test_equivalent_figures_preserve_support(claim, source):
    result = apply_code_checks(claim, article(source), model_verdict([1]))
    assert result.verdict == "supported"
    assert result.quote_check_passed and result.number_check_passed
    assert result.reason == "Model explanation."


@pytest.mark.parametrize(("claim", "source"), [
    ("60 MW", "40 MW"), ("200 MWh", "200 MW"), ("500 MVA", "500 MW"),
    ("US$1.8 billion", "RM1.8 billion"), ("US$27 billion", "RM27 billion or US$6.8 billion"),
    ("A$500 million", "AUD 5 billion"), ("RM12 billion", "RM12.7 bilion"),
    ("Q3 2026", "Q3 2027 and Q4 2026"), ("Q3 2026", "Q2 2026"),
    ("280 MW", "1,280 MW"), ("48 MW", "148 MW"),
    ("RM1.2 million", "RM1.2 bilion"), ("1.2 billion", "12万"),
    ("December 5", "5月12日"), ("December 5, 2026", "2027年12月5日"),
    ("5 December", "December 1, with 5 sites opening"),
    ("three data centres", "two data centres"),
    ("0.7%", "0.7 MW"), ("-3%", "+3%"),
    (".7%", "7%"), ("20 TB", "20 GB"), ("0.5 ms", "0.5 kg"),
    ("1H2026", "1H2027"), ("H1 2026", "H2 2026"),
    ("RM3 per MW", "RM3 million per MW"),
    ("three percentage points", "3%"),
    ("CAD200", "The budget is pending."), ("CAD 200", "NZD 200"),
    ("RM3 per MWh", "RM3 per kWh"), ("5 MW", "5 MW/h"),
    ("10,000", "一万亿"), ("one trillion", "1万"),
    ("in December", "the campus opens in June"),
    ("opens on Tuesday", "opens on Wednesday"),
    ("a billion", "the cost is unknown"), ("-RM1 million", "RM1 million"),
    ("5 MW", "one hundred and five megawatts"),
])
def test_mismatch_overrides_support_with_a_reason(claim, source):
    result = apply_code_checks(claim, article(source), model_verdict([1]))
    assert result.verdict == "contradicted"
    assert result.quote_check_passed and not result.number_check_passed
    assert result.reason and result.reason != "Model explanation."


@pytest.mark.parametrize("verdict", ["supported", "contradicted", "not_in_source"])
def test_only_cited_sentences_can_supply_a_number(verdict):
    source = article("The first phase will provide 40 MW.", "The second phase will add 60 MW.")
    result = apply_code_checks("The first phase will provide 60 MW.", source, model_verdict([1], verdict))
    assert result.verdict == "contradicted"
    assert not result.number_check_passed
    assert "60" in result.reason


@pytest.mark.parametrize(("numbers", "article_id"), [
    ([], "source-a"), ([2], "source-a"), ([1, 99], "source-a"), ([1], "other"),
])
@pytest.mark.parametrize("verdict", ["supported", "contradicted", "not_in_source"])
def test_failed_quote_check_precedes_number_check(numbers, article_id, verdict):
    source = article("The campus has 40 MW.")
    raw = model_verdict(numbers, verdict, article_id)
    result = apply_code_checks("The campus has 60 MW.", source, raw)
    assert result.verdict == "not_in_source"
    assert not result.quote_check_passed and not result.number_check_passed
    assert result.article_id == source.id and result.sentence_numbers == []
    assert result.reason and result.reason != raw.reason
    assert raw.sentence_numbers == numbers and raw.verdict == verdict


def test_c03_two_citations_supply_distinct_figures():
    source = article("Halcyon is buying a 70% stake.", "The deal needs approval.",
                     "Merbok operates two data centres with 48 MW of IT capacity.")
    raw = model_verdict([3, 1])
    result = apply_code_checks("Halcyon is buying a 70% stake in Merbok, which runs 48 MW "
                               "across two Cyberjaya data centres.", source, raw)
    assert result.verdict == "supported" and result.number_check_passed
    assert result.sentence_numbers == [3, 1]


@pytest.mark.parametrize("verdict", ["contradicted", "not_in_source"])
def test_matching_figures_preserve_attribution_verdict_and_reason(verdict):
    source = article("Project Atlas would have up to 500 MW.",
                     "Project Mars is a 90 MW campus with an estimated investment of AUD 1.2 billion.")
    result = apply_code_checks("Project Atlas is a 90 MW campus with an estimated investment "
                               "of A$1.2 billion.", source, model_verdict([1, 2], verdict))
    assert result.verdict == verdict and result.reason == "Model explanation."
    assert result.quote_check_passed and result.number_check_passed
