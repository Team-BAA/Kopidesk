"""The contract shared by writers and readers of a stored desk run."""

from collections.abc import Callable, Hashable, Sequence
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, NonNegativeInt,
    PositiveFloat, PositiveInt, model_validator,
)

type Verdict = Literal["supported", "contradicted", "not_in_source"]
type StoryLabel = Literal["confirmed", "reported", "unconfirmed"]
type ReadDepth = Literal["full_text", "summary_only", "web_search"]
type SourceType = Literal["primary", "trade", "general", "vendor"]
type ArticleExtractor = Literal["trafilatura", "crawl4ai"]
type SourceStatus = Literal["ok", "degraded", "down"]
type StoryStatus = Literal["new", "updated"]
type Role = Literal["executive", "finance", "sales"]
type Language = Literal["en", "ms", "zh"]
type AudioPreset = Literal["anchor", "exec60", "podcast"]
type EnglishVoice = Literal["british", "american"]
ENGLISH_VOICES: tuple[EnglishVoice, ...] = ("british", "american")


type BriefKind = Literal["normal", "outage_test", "planted_error_test"]
type Text = Annotated[str, Field(min_length=1)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DeskSource(Record):
    id: Text
    name: Text
    url: HttpUrl
    language: Language
    source_type: SourceType
    feed_address: HttpUrl | None = None
    article_extractor: ArticleExtractor = "trafilatura"


class PinnedStory(Record):
    id: Text
    note: Text


class DeskSummary(Record):
    id: Text
    name: Text


class Desk(Record):
    id: Text
    name: Text
    industry: Text
    company_lens: Text
    regions: list[Text]
    languages: list[Language]
    roles: list[Role]
    sources: list[DeskSource]
    watchlist: list[Text]
    signals: list[Text]
    exclusions: list[Text]
    pinned_thread_ids: list[Text]
    pinned_stories: list[PinnedStory] = Field(default_factory=list)
    status: Literal["unreviewed", "approved"] = "unreviewed"


class Sentence(Record):
    number: PositiveInt
    text: Text


class Article(Record):
    id: Text
    source_id: Text
    outlet: Text
    url: HttpUrl
    language: Language
    source_type: SourceType
    read_depth: ReadDepth
    sentences: list[Sentence]


class PendingCitation(Record):
    article_id: Text
    status: Literal["pending"]


class Evidence(Record):
    article_id: Text
    status: Literal["assessed"] = "assessed"
    verdict: Verdict
    sentence_numbers: list[PositiveInt]
    reason: Text | None = None
    quote_check_passed: bool = False
    number_check_passed: bool = False


class Claim(Record):
    label: StoryLabel = "unconfirmed"
    id: Text
    text: Text
    evidence: list[Evidence | PendingCitation] = Field(min_length=1)


def claim_strength(claim: Claim, articles: dict[str, Article]) -> tuple[StoryLabel, bool]:
    if any(isinstance(e, PendingCitation) or e.verdict == "contradicted" for e in claim.evidence):
        return "unconfirmed", False
    full = [articles[e.article_id] for e in claim.evidence
            if isinstance(e, Evidence) and e.verdict == "supported" and e.quote_check_passed
            and e.number_check_passed and articles[e.article_id].read_depth == "full_text"]
    if any(a.source_type == "primary" for a in full):
        return "confirmed", True
    if len({a.source_id for a in full if a.source_type in {"general", "trade"}}) >= 2:
        return "reported", True
    return "unconfirmed", bool(full)


LABEL_ORDER = ("unconfirmed", "reported", "confirmed")


class CitedLine(Record):
    text: Text
    claim_ids: list[Text] = Field(min_length=1)


class DraftClaim(Record):
    text: Text
    article_ids: list[Text] = Field(min_length=1)


class WriterDraft(Record):
    headline: Text
    summary: list[Text]
    claims: list[DraftClaim]


class Disagreement(Record):
    article_ids: list[Text] = Field(min_length=2)
    description: Text


def unique_index[T, K: Hashable](items: Sequence[T], key: Callable[[T], K]) -> dict[K, T]:
    index = {key(item): item for item in items}
    if len(index) != len(items):
        raise ValueError("Duplicate identifier within a stored record")
    return index


def validate_evidence(evidence: Sequence[Evidence | PendingCitation], articles: dict[str, Article]) -> None:
    unique_index(evidence, lambda check: check.article_id)
    for check in evidence:
        article = articles.get(check.article_id)
        if article is None:
            raise ValueError(f"Unknown evidence article {check.article_id}")
        if isinstance(check, PendingCitation):
            continue
        numbers = {s.number for s in article.sentences}
        if not numbers.issuperset(check.sentence_numbers):
            raise ValueError(f"Unknown sentence in article {article.id}")
        if check.verdict in ("supported", "contradicted") and not check.sentence_numbers:
            raise ValueError(f"{check.verdict} evidence needs a cited sentence")


class Story(Record):
    id: Text
    headline: CitedLine
    summary: list[CitedLine]
    label: StoryLabel
    status: StoryStatus
    updated_since: date | None = None
    why_it_matters: dict[Role, Text]
    articles: list[Article]
    claims: list[Claim]
    checked_claim_count: NonNegativeInt
    disagreements: list[Disagreement]
    draft: WriterDraft
    thread_id: Text | None = None
    timeline_event_count: NonNegativeInt | None = None  # Absent from older brief snapshots.

    @model_validator(mode="after")
    def validate_story(self) -> Self:
        if (self.status == "updated") != (self.updated_since is not None):
            raise ValueError("updated_since is required for updated stories only")
        articles = unique_index(self.articles, lambda article: article.id)
        for article in self.articles:
            unique_index(article.sentences, lambda s: s.number)
        for item in [*self.draft.claims, *self.disagreements]:
            if not set(item.article_ids).issubset(articles):
                raise ValueError("Draft or disagreement refers to an unknown article")

        claims = unique_index(self.claims, lambda claim: claim.id)
        cited = {cid for line in [self.headline, *self.summary] for cid in line.claim_ids}
        if cited != claims.keys():
            raise ValueError("Published lines must refer to the story's factual claims")

        legacy = all("label" not in c.model_fields_set for c in self.claims)
        checked = 0
        for claim in self.claims:
            validate_evidence(claim.evidence, articles)
            claim.label, verified = claim_strength(claim, articles)
            checked += verified
        if self.checked_claim_count != checked:
            raise ValueError("checked_claim_count must match verified full-text claims")
        weakest = min((LABEL_ORDER.index(c.label) for c in self.claims), default=0)
        if LABEL_ORDER.index(self.label) > weakest:
            if legacy:
                self.label = LABEL_ORDER[weakest]
            else:
                raise ValueError("The story label cannot exceed its weakest claim")
        return self


class TimelineEvent(Record):
    date: date
    text: Text
    source_url: HttpUrl


class Thread(Record):
    id: Text
    title: Text
    story_ids: list[Text]
    events: list[TimelineEvent]


class Correction(Record):
    story_id: Text
    before: Text
    after: Text | None  # null records removal
    evidence: list[Evidence] = Field(min_length=1)
    planted: bool = False


class Funnel(Record):
    articles: NonNegativeInt
    sources: NonNegativeInt
    languages: NonNegativeInt
    grouped_stories: NonNegativeInt
    published_stories: NonNegativeInt


class LeftOutItem(Record):
    title: Text
    reason: Text


class TrackRecord(Record):
    fetched: NonNegativeInt
    kept: NonNegativeInt
    passed_checking: NonNegativeInt
    used: NonNegativeInt
    failures: NonNegativeInt


class SourceHealth(Record):
    source_id: Text
    outlet: Text
    status: SourceStatus
    last_fetch: AwareDatetime | None
    fallback: Text | None = None
    reason: Text | None = None
    extractor: ArticleExtractor | None = None
    track_record: TrackRecord
    underperforming: bool = False


class AudioFile(Record):
    file: Text
    duration_seconds: PositiveFloat


type GlossLanguage = Literal["ms", "zh"]
type QuoteGlosses = dict[GlossLanguage, dict[Text, Text]]


class RunMetrics(Record):
    elapsed_seconds: float = Field(ge=0, allow_inf_nan=False)
    input_tokens: NonNegativeInt
    cached_input_tokens: NonNegativeInt
    output_tokens: NonNegativeInt
    web_search_calls: NonNegativeInt
    audio_seconds: float = Field(ge=0, allow_inf_nan=False)
    estimated_usd: float = Field(ge=0, allow_inf_nan=False)
    partial: bool
    completed: bool


class Brief(Record):
    id: Text
    desk_id: Text
    desk_name: Text
    kind: BriefKind
    run_at: AwareDatetime
    funnel: Funnel
    stories: list[Story]
    withheld_stories: list[Story] = Field(default_factory=list)
    threads: list[Thread]
    corrections: list[Correction]
    left_out: list[LeftOutItem]
    talking_points: list[Text]
    quiet_day: bool
    coverage_footer: Text
    run_metrics: RunMetrics | None = None
    source_health: list[SourceHealth]
    audio: dict[AudioPreset, AudioFile]
    quote_glosses: QuoteGlosses = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_snapshot(self) -> Self:
        stories = unique_index(self.stories, lambda s: s.id)
        threads = unique_index(self.threads, lambda t: t.id)
        unique_index(self.source_health, lambda s: s.source_id)
        if len(stories) != self.funnel.published_stories:
            raise ValueError("published_stories must match the stored stories")
        for story in self.stories:
            if story.thread_id is not None:
                thread = threads.get(story.thread_id)
                if thread is None or story.id not in thread.story_ids:
                    raise ValueError("Story must belong to its referenced thread")
        archive = unique_index([*self.stories, *self.withheld_stories], lambda s: s.id)
        for correction in self.corrections:
            story = archive.get(correction.story_id)
            if story is None:
                raise ValueError("Correction must refer to a stored story")
            validate_evidence(correction.evidence, {a.id: a for a in story.articles})
        return self
