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
type SourceStatus = Literal["ok", "degraded", "down"]
type StoryStatus = Literal["new", "updated"]
type Role = Literal["executive", "finance", "sales"]
type Language = Literal["en", "ms", "zh"]
type AudioPreset = Literal["anchor", "exec60", "podcast"]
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


class PinnedStory(Record):
    id: Text
    note: Text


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


class Citation(Record):
    article_id: Text
    verdict: Verdict | None  # None until the checker has assessed this source.
    sentence_numbers: list[PositiveInt]
    reason: Text | None = None
    quote_check_passed: bool = False
    number_check_passed: bool = False

    @model_validator(mode="after")
    def validate_pending(self) -> Self:
        if self.verdict is None and (
            self.sentence_numbers or self.quote_check_passed or self.number_check_passed
        ):
            raise ValueError("Pending citations cannot carry checker results")
        return self


class Evidence(Citation):
    verdict: Verdict


class Claim(Record):
    id: Text
    text: Text
    evidence: list[Citation] = Field(min_length=1)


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


def validate_evidence(evidence: Sequence[Citation], articles: dict[str, Article]) -> None:
    unique_index(evidence, lambda check: check.article_id)
    for check in evidence:
        article = articles.get(check.article_id)
        if article is None:
            raise ValueError(f"Unknown evidence article {check.article_id}")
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

        checked = 0
        verified_sources = set()
        for claim in self.claims:
            validate_evidence(claim.evidence, articles)
            if any(check.verdict in (None, "contradicted") for check in claim.evidence):
                continue
            supported_by = [
                articles[check.article_id] for check in claim.evidence
                if check.verdict == "supported" and check.quote_check_passed
                and check.number_check_passed and articles[check.article_id].read_depth == "full_text"
            ]
            if supported_by:
                checked += 1
                verified_sources.update((a.source_id, a.source_type) for a in supported_by)
        if self.checked_claim_count != checked:
            raise ValueError("checked_claim_count must match verified full-text claims")
        if self.label != "unconfirmed" and checked != len(self.claims):
            raise ValueError("Only fully checked stories can be confirmed or reported")
        if self.label == "confirmed" and not any(t == "primary" for _, t in verified_sources):
            raise ValueError("A confirmed story needs verified primary evidence")
        if self.label == "reported":
            if len({sid for sid, _ in verified_sources}) < 2 or not any(
                kind in ("trade", "general") for _, kind in verified_sources
            ):
                raise ValueError("A reported story needs multiple verified outlets including press")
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
    track_record: TrackRecord


class AudioFile(Record):
    file: Text
    duration_seconds: PositiveFloat


class Brief(Record):
    id: Text
    desk_id: Text
    desk_name: Text
    kind: BriefKind
    run_at: AwareDatetime
    funnel: Funnel
    stories: list[Story]
    threads: list[Thread]
    corrections: list[Correction]
    left_out: list[LeftOutItem]
    talking_points: list[Text]
    quiet_day: bool
    coverage_footer: Text
    source_health: list[SourceHealth]
    audio: dict[AudioPreset, AudioFile]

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
        for correction in self.corrections:
            story = stories.get(correction.story_id)
            if story is None:
                raise ValueError("Correction must refer to a stored story")
            validate_evidence(correction.evidence, {a.id: a for a in story.articles})
        return self
