# Codex log

## 5 December 2026 · #8 Repo skeleton

Codex set up the Python API, its first pytest check and the frontend build. The team chose Python 3.13, removed email from scope and requested a direct commit to `main`.

On one Windows laptop, `uv sync` installed Python 3.13.18, one pytest test passed, and FastAPI served its schema and docs. With Node 24, Vite served the React entry and Tailwind CSS, and the production build wrote to `backend/static/`. The remaining team laptops still need a smoke check.

## 5 December 2026 · #13 Propose a desk

Codex added a setup endpoint that takes the desk description, requests a structured
proposal with web search, and saves a SQLite draft. It includes docs/sources.md
when available. Four offline backend tests passed, including draft retrieval and
an incomplete-search failure. Live model and trace verification are pending.
## 5 December 2026 · #9 Stored-brief contract

The team confirmed the fixed values and three brief kinds. Codex wrote the round-trip test first, then added Pydantic models and SQLite storage for desks and completed runs. The offline tests reopen a saved brief, follow a citation to its original Malay sentence, and retrieve the normal brief after both demo runs.

## 5 December 2026 · #14 Source scorecard

POST /desks/drafts/{id}/vet checks the proposal's sites and feeds and saves each
recommendation with its draft. Poll GET /desks/drafts/{id} and compare the
scorecard length with the number of proposed sources to display progress.
Retry the POST to finish missing rows. Rows report the source index, access,
latest dated entry, count observed in the feed over seven days, sample size,
relevance (0–10 when assessed), source type, verdict and reason.

The setup model receives the five newest dated feed titles and excerpts, or the
available sample for a shorter feed. A missing or undated feed yields a rejection
with no relevance score. Network and model behaviour were tested with fixtures.

## 5 December 2026 · #40 Story questions

POST /desks/{desk_id}/stories/{story_id}/questions takes a JSON question. It uses the current brief's selected story and its stored source sentences. The response contains a display label, a coverage flag, the answer and cited passages with outlet names and links. The #32 story view can render this separately from the checked claims. Recorded responses exercised a cited Johor capacity answer, a question outside the source material and invalid citations. Live answer quality remains to be verified.
## 5 December 2026 · #15 Approve and save a desk

After a person reviews the completed scorecard at GET /desks/drafts/{id}, their
Approve action calls POST /desks/drafts/{id}/approve with a JSON object. An
empty object approves a regular desk. Only accepted, reachable feeds are
included. The source proposal and scorecard remain available for review.

For the stage desk, send `{"name":"Johor and Australia data centre desk","demo_backup":true}`.
This reads the bullet or numbered list under the “Pinned stories” heading in
docs/sources.md. If the source notes live elsewhere, include their reviewed
story notes in the `pinned_stories` array of strings. Each note receives a
stable thread ID. Demo approval requires pins. Save the real desk once before
rehearsal and GET /desks/demo-backup to switch to the most recently backed-up
configuration, even if a new proposal is still being generated.

Approval saves the desk and requested backup in one SQLite transaction in
KOPIDESK_DB. The daily-run command in #19 should call
`BriefStore.load_run_desk(desk_id)` before fetching, stop when it returns None,
and use each source's feed_address. GET /desks/{id}/approved exposes the same
guarded loader. Existing samples remain readable through the brief endpoints.

Offline checks cover approval after vetting, rejected sources, missing pins,
ordinary desks, SQLite reload, duplicate and conflicting approval, backup
retrieval, and exclusion of sample and draft desks from the daily-run loader.

## 5 December 2026 · #19 Fetch and extract

Codex added `uv run python -m backend.daily_run DESK_ID`. It loads the approved
desk, reads its feeds over a rolling 48-hour window in Malaysia time, and prints
the SQLite ingestion run ID. Use `BriefStore.load_ingestion_run(run_id)` to
retrieve each source's fetch outcomes and articles for the next pipeline step.
Each article carries the exact numbered text available at extraction. A failed
article read or extraction uses the feed summary when available.

Bryan chose to keep the title and publication date in the ingestion result
alongside the existing article contract. Offline fixtures cover Malay and Chinese
sentences, decimal amounts, the time window, fetch failures, and reloading an
earlier run after a publisher edits an article.

## Issue #42 · Health record and fallbacks

The daily run records timestamped feed and article attempts, retrying failed reads
once with fresh responses. If a gap remains, it searches the outlet's domain.
Partial evidence keeps the outlet degraded. An empty but readable feed is healthy.
The run preserves the original numbered feed summaries or search excerpts.

For #22 and #44, load the ingestion run by ID. Copy its source_health rows to
the brief and include its coverage_footer text alongside the writer's funnel
counts. Both are frozen before scoring. The health rows use the existing brief
contract. The later checking and use counts belong to #45. Offline tests
replayed transient errors, unusable searches, quiet feeds and SQLite reloads.
Bryan requested independent issue branches. No model or contract override.

## Issue #43 · Simulated outage and Reset

Prepare a source's outage edition before rehearsal with
`uv run python -m backend.outage_demo DESK_ID SOURCE_ID`. An isolated copy of
the database runs the pipeline with the selected feed disabled. Its two failed
attempts take the usual outlet-search fallback. Only the stored outage brief
is copied back. Preparation can be repeated for a new normal edition.

Bryan approved POST /desks/{desk_id}/demo/sources/{source_id}/outage to select
the prepared test, POST /desks/{desk_id}/demo/sources/{source_id}/rerun for
a single-source health update, and POST /desks/{desk_id}/demo/reset. GET
/desks/{desk_id}/source-health includes the latest rerun. The displayed brief
keeps the prepared footer. Reset restores the pre-outage source list and
clears both outage and planted-error selections. A late rerun cannot re-enable
a reset test. Offline replay exercised all three routes and preparation.

## Issue #21 · Score, drop and group

The daily command saves its ingestion snapshot, then scores articles against the approved desk and groups coverage of each event across outlets. Scores of 6–10 qualify. Duplicate links receive 0 and a reason, with full text preferred over a summary. Separate reports can support the same event. The scorer accepts optional per-source weights from #45.

For #22 and #37, use `BriefStore.load_article_selection(run_id)` alongside `load_ingestion_run(run_id)`. The selection contains scores and reasons keyed by article ID, groups of those IDs ordered by highest relevance, the “Left out today” list and funnel counts. Sources and languages count distinct values among articles read. Published stories stay at zero until the writer publishes. An absent selection means that stage has not completed, while a completed quiet run has an empty group list.

## 5 December 2026 · #20 Web search gap fill

Bryan selected `gpt-6.2-sol` for web search. Codex added one traced search per
watchlist item after the feed step in the daily run. It keeps dated excerpts
from the previous 24 hours under `web_search`, numbers their sentences, and
skips URLs already stored by a feed or an earlier search. The same search
function accepts a single outlet domain or a different date window for a story.

Review caught an empty-result ambiguity. If the agent proposes articles and
none of their URLs match the search tool's sources, the run now records the
failure under `search_errors` for that item. Offline tests exercised both sides
of the time window, feed precedence, SQLite reload, continuation after an
incomplete search, and the single-call limit on the SDK request itself.

## Issue #37 · Match stories to threads

After article selection, the daily run compares grouped coverage with the same desk’s prior threads. The matcher returns a candidate thread ID or null. Code derives “updated since” from the latest recorded event through the run’s Malaysia date. For a new or undated thread, the first report supplies a linked publication date. Timeline extraction after checking belongs to #39.

For #22, read `BriefStore.load_thread_matches(run_id).stories` in selection order. Each entry includes the article IDs, stable story ID, thread ID, status and date. For thread membership and events, call `thread_history(desk_id, run_at)` and take the threads dictionary. The stage can use existing normal briefs before backfill data is available. A repeated group keeps its original classification unless its supporting date was corrected.

## Issue #48 · News-anchor narration

To rehearse with the checked sample, load it with `uv run python -m backend.load_sample`. With OpenAI access configured, run `uv run python -m backend.anchor_audio sample-data-centres sample-2026-12-05`. For a different stored brief, supply its desk ID, brief ID and optionally `--kind`. The command prints the playable WAV URL and its measured duration.

The anchor uses Cedar, opens with an AI-voice notice, speaks each stored label and finishes each story with its role analysis. Executive analysis is preferred when available. The script agent selects stored summary lines and neutral transitions. The WAV, speaker-tagged transcript and brief audio metadata are committed together in SQLite. A repeated request for the same saved content reuses its recording.

The daily audio step looks up the exact normal brief by desk ID and ingestion run ID, after thread matching. The writer and checker must save the final brief under that ID before this step. Adrian’s player can read `brief.audio.anchor.file` and `duration_seconds` and hide the controls until audio is available.

## Issue #38 · Pinned story history backfill

Run `uv run python -m backend.history_backfill DESK_ID` once for an approved
desk. The command searches each reviewed pin over the previous 30 days and
uses gpt-6-luna to select dated source sentences. Code checks the complete
calendar date in the selected sentence and takes the event text and URL from
the stored search result. A pin with no dated evidence gets an empty thread.

Completed pins survive a restart. The daily matcher reads the seeded threads
through the existing thread_history method. Published brief snapshots keep
their own timelines. Offline tests covered missing and ambiguous dates,
out-of-window events, invalid citations, replay and partial completion.
Bryan requested independent issue branches. No model or contract override.

## Issue #49 · Executive audio

Run `uv run python -m backend.anchor_audio sample-data-centres sample-2026-12-05 --preset exec60` to record the executive edition of the saved sample. The daily audio step records both editions when the checked brief for that run is present. The brief page switches between the available recordings and shows each file’s measured duration. Short editions can finish early.

## 5 December 2026 · #25 Claim checker

Codex built `await check_story(draft, articles)` in `backend.claim_checker` against
the stored `WriterDraft` contract. It returns one evidence list per draft claim,
in the same order, with one result per distinct cited article. Each article gets
one tool-free `gpt-6.2-sol` call with its original numbered sentences. The
production path applies #26 to every verdict. Contradictions retain the cited
source wording for the repair step. Bryan requested no implementation overrides.

The #29 recording harness can call `await check_claim(text, article, model=...)`
to capture the model's raw verdict. An offline compatibility check exercised all
ten core inputs using test doubles. The model pass rate awaits Bryan's live
recording. The daily-run integration follows in #27 after the writer handoff.

## 5 December 2026 · #28 Plant-an-error switch

Bryan confirmed `PUT /desks/{desk_id}/demo/plant-an-error` and assigned the React
button to Adrian. Send `{"enabled": true}` or `{"enabled": false}` and render
the returned brief. The existing Corrections view labels rows with `planted: true`.

Codex added a test snapshot for each normal edition. First enable changes one
figure in a copy of a verified draft claim, then sends only its story through
the checker and repairer. The snapshot is selectable after the number check
catches the error and the checked repair restores the original figure. Enable
once and turn it off before the demo to prepare the offline fallback. Subsequent
enables on that edition select the saved snapshot. Off and Reset cancel a pending
enable. A 409 indicates a conflicting demo or an unavailable checked repair.

## Issue #39 · Daily updates to pinned timelines

After checking, the daily run uses the saved article sentences for each matched pin to select new events. The source must state a complete event date on or before the run’s Malaysia date. Each event keeps its source sentence and link. The brief stores the updated thread and each story’s `timeline_event_count` together, before audio. The story page can use a positive count to link to that thread. Unpinned stories get zero. Older snapshots can omit the count.

On the current pipeline a writer draft with pending citations keeps the previous timeline. The checking and repair integration in #27 should pass its final brief to this publication step. Offline replay covers both the pending and assessed paths.

## Issue #51 · Email the stored brief

Set `KOPIDESK_PUBLIC_URL` in the demo laptop’s local `.env` to the current public origin from #52. Use the same `KOPIDESK_DB` as the running app. Preview the current desk as a static HTML email with:

```sh
uv run --env-file .env python -m backend.brief_email sample-data-centres > brief-preview.html
```

For the phone demo, set `RESEND_API_KEY` to a key with sending access, `KOPIDESK_EMAIL_FROM` to a sender address on the domain verified in Resend, and `KOPIDESK_EMAIL_TO` to the demo recipient in the local `.env`. Run the same command with `--send` and without the output redirection. Open the email on the phone and tap **Open the desk in KopiDesk**. Its text reflects the saved edition at send time. The link opens the current view for that desk.

A successful submission prints the Resend email ID. Open the received message on the phone to verify delivery. The local send record suppresses duplicate submissions for the same edition and recipient. If Resend rejects the credentials or sender, fix the configuration and retry. If the result is uncertain, check the email logs in Resend before taking further action.

## Issue #50 · Two-host podcast

For a rehearsal, load the checked sample with `uv run python -m backend.load_sample`, then run `uv run python -m backend.anchor_audio sample-data-centres sample-2026-12-05 --preset podcast` with OpenAI access configured. Select **Podcast** in the brief’s **Audio edition** menu. Marin introduces each labelled headline and asks a question. Cedar answers with the selected summary, any recorded disagreements and the stored role analysis. Playback uses the saved WAV.

## Issue #27 · Repair, Corrections and labels

The daily run freezes the complete writer edition in SQLite before checking its
draft claims. A contradiction goes to gpt-6.1-terra for one rewrite, then the
checker and deterministic checks assess the proposed wording. Unsupported
claims are removed. Each correction keeps the original wording and evidence.
Published copy uses the surviving checked wording. Claims backed only by excerpts
stay unconfirmed and contribute zero to the checked count.

Bryan chose to withhold stories with no surviving claims while preserving their
drafts and source passages for Corrections in withheld_stories. The frontend
teammate should include the Corrections reader in the next production bundle.
For #28, load_writer_edition(desk_id, run_id) returns the untouched pre-check
edition, including claim IDs, line links, roles and talking points.

## Issue #46 · Source replacement

Before the demo, prepare the outage and its replacement with `uv run --env-file .env python -m backend.outage_demo DESK_ID SOURCE_ID --replacement` using the approved desk and its current normal brief. This preparation uses web search and the setup scorecard. Inspect the verdict before presenting. Rerunning preparation retries a rejected candidate.

Activate the prepared outage with `POST /desks/{desk_id}/demo/sources/{source_id}/outage`. Open `/?desk=DESK_ID#source-health` to see the candidate. **Approve** swaps that outlet into the desk. **Ignore** dismisses the card. **Reset outage demo** restores the original lineup and brief. Activate the outage again to replay the stored suggestion.

Outside the demo, **Find replacement** runs on demand for down, degraded or underperforming sources.

## Issue #45 · Source track record

The daily run saves one set of counts per configured source in each brief. Fetched
and kept articles are counted by publisher URL, ignoring tracking tags and fragments.
A published citation counts as used when it supports the final claim and passes
the quote and number checks. Full-text citations satisfying those checks also count
as passed checking. Multiple claims and multiple versions of a URL count once per
measure. Failures count fetch URLs still failing after retries.

A source is flagged after three consecutive normal briefs in which it supplied no
usable citation and either returned articles or had a fetch failure. The next
run sends a weight of 0.9 to the scorer for that source. A quiet, healthy run
or a usable citation clears the flag. Simulated outages and planted errors do
not contribute to the history.

Bryan chose `source_health[].underperforming` with a default of `false` for older
briefs. Bryan also approved using that flag for replacement eligibility. The health
panel already shows the five counts. Adrian owns the visual badge.

## Issue #121 · Reject partial article responses

The default article reader checks the HTTP status before sending the body to
trafilatura. HTTP 206 now triggers a fresh fetch. A successful HTTP 200 retry
with extractable text can supply full-text evidence. After two partial responses,
the reader stores the feed summary when available.

Offline tests reproduce both paths with stored RSS and HTML. They reload the
article from SQLite and verify that only the full-text result can count toward
the story’s checked claims.

## Issue #23 · JavaScript article extraction

During desk approval, select “Render JavaScript” on the accepted feeds that
need it. The approval API takes their zero-based scorecard indices in
`javascript_source_indices`. Existing desks default to trafilatura.

On the ingestion machine, install Chromium once with
`uv run --extra browser python -m playwright install chromium`. Run the desk
with `uv run --extra browser python -m backend.daily_run DESK_ID` to enable
Crawl4AI. The ordinary installation still runs every desk. An unavailable
browser or failed extraction retains the feed summary with summary_only depth.
The source-health row records the article extractor attempted in this run.

Bryan requested this stretch issue directly. A Chromium fixture loaded a
separate script to render its article text. Offline tests cover extraction
selection, original numbered sentences, retries, fallback and SQLite reload.

## Issue #17 · Optional second desk

The data centre desk remains the main presentation. The header offers a desk switch once two desks have stored normal briefs. The reader opens the designated demo desk first, then falls back to the first stored desk with a normal edition. Switching desks opens its most recent normal edition without resetting a presenter's outage or planted-error test. Story links and the return link preserve that choice.

The setup agent researched a separate Southeast Asian e-commerce marketplace desk for the closing beat. Its live [source scorecard](demo/sea-ecommerce/scorecard.json) records each candidate, feed address, freshness, relevance and recommendation. Alex approved Lowyat.NET. The [presenter instructions](demo/sea-ecommerce/README.md) load the checked edition and its three saved recordings into the same working database as the primary desk.

## Issue #61 · English translations for source quotes

A completed run translates cited Malay and Chinese sentences with `gpt-6.1-terra` after the verdicts and deterministic checks. The claim view and Corrections show **English translation** below the original. A sentence shared by several citations uses one stored translation. If translation is unavailable, the original evidence is still published.

For the frozen normal Data Centres brief from #54, set `KOPIDESK_DB` to the working copy on the presentation laptop and run this from the repository root with OpenAI access before going offline:

```sh
uv run --env-file .env python -m backend.quote_glosses 26554a8a-14c1-481b-b052-f68489975116 4dff939c-cd29-4ae2-afce-94451b64526a
```

The command fills missing translations for that edition. It can be repeated after a provider interruption. To update another stored edition, supply its desk and brief IDs and, for a demo snapshot, `--kind outage_test` or `--kind planted_error_test`. An edition with only English citations requires zero translation calls. Include the updated frontend in the presentation bundle to display the translations.

### #115 — Select an English voice

The anchor, executive and podcast editions each offer Original, British English and American English when their recordings are present. A normal checked run prepares the voices from each saved script. The browser reads the finished WAV files from the app, including offline. Each extra voice costs one speech rendering per edition. The script writer runs once per edition.

To add the voices to a saved demo, back up the SQLite file, point `KOPIDESK_DB` at the working copy and run the following from the repository root with the speech API key configured:

```sh
uv run --env-file .env python -m backend.anchor_audio DESK_ID BRIEF_ID --preset all --voice all
```

The command reuses completed recordings. Rebuild the frontend with `npm run build` in `frontend/` to show the Voice selector on the presentation laptop.

### #119 — Replay checked citations in the shipped sample

The Johor summary and claim now say that AirTrunk began operations at its JHB1
campus in Johor. Both cited passages support that wording. The previous wording
included an outlet count that neither passage stated. The story keeps both
citations and its reported label.

The offline sample test reruns the quote and number checks on each published
citation using its stored passage. It then verifies each claim label and each
story’s checked count. Separate cases cover summary-only and web-search evidence.

### #64 — Translate a checked brief and its narration

Open the normal daily brief and choose **Brief language**. Choose **Bahasa Melayu**, **Mandarin · 简体中文**, or **Cantonese · 廣東話**. The first time, click **Prepare translation and audio** with the app online and its server-side OpenAI key configured. Each selection prepares one written edition and one news-anchor recording. Repeat for the other languages you want on the presentation laptop. The English original remains available in the same selector.

The app saves completed translations and recordings in the SQLite database. Reopening a prepared edition or following its story links uses stored data. If speech is interrupted, the written edition is available and **Prepare audio** retries speech. The original-language source quotes, citations, evidence labels and claim counts stay attached to each story. Translation uses `gpt-6.1-terra`; narration uses `gpt-4o-mini-tts`. Cantonese has a separate Traditional Chinese script and spoken delivery. Listen to the prepared editions with a fluent speaker before presenting.
