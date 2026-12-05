# Implementation plan: GitHub issues handoff

This tab turns the design into 11 main tasks, each with up to five sub-tasks, tagged by priority, track and milestone, so the next agent can create the GitHub issues and project board.

## How to use this tab

The next agent (Claude Code in VS Code) creates GitHub issues and the project board from this tab. It plans; it does not build.

- **Source of truth:** the design tab and this tab, exported as Markdown into the repo as `docs/design.md` and `docs/implementation-plan.md`. Claude Code cannot open this doc directly.
- **No code before the day:** only code written on 5 December counts, so issues describe what to build and how to check it, never code or snippets. The repo holds only docs until 10:00 on the day.
- **Sizes:** each sub-task is one Codex task of 20 to 45 minutes. Each main task (epic) has at most five sub-tasks.
- **Tracks** follow the team's split: frontend (pages, Corrections, health panel, email, pitch), pipeline (daily run, checker, threads, track record), audio-setup (setup agent, audio, questions). Adrian leads and integrates; shared work is tagged track:all.

## Conventions

Priorities follow the design's cut order: P0 is never cut, P1 is cut in that order if behind, P2 waits until a track's P0 and P1 are done. An epic carries the priority of its most important sub-task.

| Tag | Meaning | Done by |
| --- | --- | --- |
| P0 | The demo breaks without it | 12:30 checkpoint, or the 15:00 freeze at the latest |
| P1 | Expected in the demo; cut in the design's order if behind | 15:00 freeze |
| P2 | Nice to have | Only with spare time before 15:00 |

- **Labels:** `priority:P0`, `priority:P1`, `priority:P2`; `track:frontend`, `track:pipeline`, `track:audio-setup`, `track:all`; `type:epic`, `type:task`.
- **Milestones:** M0 Before the day (due 4 Dec) · M1 Foundations, 10:30 · M2 Checkpoint, 12:30: rough brief on screen · M3 Feature freeze, 15:00 · M4 Submission, 16:30. M1 to M4 are due 5 Dec.
- **Project fields:** Status (Todo, In progress, In review, Done), Priority, Track.
- **Titles:** epics as `[E3] Daily run: ingest to brief`; sub-tasks as `[E3.2] Web search gap fill`.
- **Issue body:** Goal · Design reference (section name in docs/design.md) · Inputs and outputs · Done when · Depends on · Notes for Codex. Sub-tasks are GitHub sub-issues of their epic.

## Epic overview

The critical path is E1 → E2 and E3 → E4 → E9. E5 builds against the sample brief from 10:30, so the frontend never waits for the pipeline.

| Epic | Priority | Track | Milestone | Depends on |
| --- | --- | --- | --- | --- |
| E0 Before-the-day prep | P0 | all | M0 | None |
| E1 Foundations and contract | P0 | all | M1 | E0 |
| E2 Setup agent: build a desk | P0 | audio-setup | M2 | E1 |
| E3 Daily run: ingest to brief | P0 | pipeline | M2 | E1; E2 for the real desk |
| E4 Claim checking and Corrections | P0 | pipeline | M3 | E3 |
| E5 Brief page and story view | P0 | frontend | M2, M3 | E1 |
| E6 Threads, timelines and questions | P1 | pipeline, audio-setup | M3 | E3 |
| E7 Desk health and track record | P1 | pipeline, frontend | M3 | E3 |
| E8 Audio and email | P1 | audio-setup, frontend | M3 | E3, E4 |
| E9 Demo readiness and submission | P0 | all | M3, M4 | E4, E5 |
| E10 Stretch | P2 | any | M3 | Matching P0 and P1 work |

## Sub-tasks: E0 to E3

### E0 Before-the-day prep (M0, no code)

| ID | Sub-task | P | Track | Done when |
| --- | --- | --- | --- | --- |
| E0.1 | Candidate sources and pinned stories | P0 | all | 20 to 30 sources checked by hand (live, recent, readable without a paywall), at least two Malay and two Chinese; two or three pinned stories chosen; saved as notes in docs/ |
| E0.2 | Checker test cases | P0 | pipeline | Ten cases written as notes: source passage, claim, expected verdict |
| E0.3 | Laptops and accounts | P0 | all | Credits redeemed; uv and Python on every laptop; Node on the frontend laptop; cloudflared; Crawl4AI browser downloaded; corporate laptop runs uv and Codex |
| E0.4 | Codex and skills | P1 | all | One cloud task and one automatic review done on a throwaway repo; skills from the design's table installed |
| E0.5 | Pitch and AGENTS.md notes | P1 | all | Opening line, one real number from the manager, demo script, AGENTS.md points as notes |

### E1 Foundations and contract (M1)

| ID | Sub-task | P | Track | Done when |
| --- | --- | --- | --- | --- |
| E1.1 | Repo skeleton | P0 | all | FastAPI app, uv project, React and Vite app, AGENTS.md; `uv sync` and the dev server run on every laptop |
| E1.2 | Stored-brief contract | P0 | all | Pydantic models for Desk, Brief, Story, Claim, Thread and Source health; SQLite read and write |
| E1.3 | Sample brief and read API | P0 | all | A realistic sample brief stored; endpoints return the latest brief, one story and source health; /docs works |
| E1.4 | Types and contract tests | P1 | all | TypeScript types generated from the schema; pytest validates the sample brief |

### E2 Setup agent: build a desk (audio-setup)

| ID | Sub-task | P | Milestone | Done when |
| --- | --- | --- | --- | --- |
| E2.1 | Propose a desk | P0 | M2 | From industry, company lens, regions, languages and roles, proposes sources, watchlist, signals and exclusions using web search |
| E2.2 | Vet sources into a scorecard | P0 | M2 | Each source rated: reachable and robots.txt, fresh, relevant on five samples, type, verdict with reason |
| E2.3 | Approve and save the demo desk | P0 | M2 | Data centre desk built from the E0.1 notes, approved and saved; the pipeline loads it |
| E2.4 | Scorecard and approve screen | P1 | M3 | Scorecard shown with Approve, usable live in the demo (track:frontend) |
| E2.5 | Second desk: Southeast Asian e-commerce | P2 | M3 | Built and stored before judging |

### E3 Daily run: ingest to brief (pipeline)

| ID | Sub-task | P | Milestone | Done when |
| --- | --- | --- | --- | --- |
| E3.1 | Fetch and extract | P0 | M2 | feedparser and trafilatura on desk sources; text split into numbered sentences; failures fall back to "summary only" |
| E3.2 | Web search gap fill | P0 | M2 | One search per watchlist item for the last 24 hours, marked "web search" |
| E3.3 | Score, drop and group | P0 | M2 | Relevance scores with drop reasons for "Left out today"; articles grouped into stories |
| E3.4 | Writer with citations | P0 | M2 | Brief saved with headline, summary, why-it-matters per role, label, talking points and quiet-day handling; every claim cites its articles |
| E3.5 | Crawl4AI fallback | P2 | M3 | Named JavaScript-heavy sources extract through Crawl4AI |

## Sub-tasks: E4 to E7

### E4 Claim checking and Corrections (pipeline, M3)

| ID | Sub-task | P | Done when |
| --- | --- | --- | --- |
| E4.1 | Checker agent | P0 | GPT-6.2 Sol, one call per story and source; each claim gets Supported, Contradicted or Not in source with the sentence numbers relied on |
| E4.2 | Quote and number checks in code | P0 | Cited sentences exist in that article; numbers, amounts and dates match across formats; a mismatch counts as Contradicted |
| E4.3 | Repair, Corrections and labels | P0 | One repair pass; before and after stored; claims backed only by summaries or web search marked Unconfirmed; "4 of 4 claims checked" counts stored |
| E4.4 | Plant-an-error switch | P0 | Labelled test switch changes one number before checking; the fix appears in Corrections |
| E4.5 | Checker tests | P1 | The E0.2 cases run as pytest; pass rate printed per model |

### E5 Brief page and story view (frontend)

| ID | Sub-task | P | Milestone | Done when |
| --- | --- | --- | --- | --- |
| E5.1 | Brief page | P0 | M2 | Against the sample: header, read-to-brief funnel, story cards, labels, claim counts, Analysis tags, role switch, left-out list, coverage footer |
| E5.2 | Story view | P0 | M3 | Sources with language and depth read, disagreements, claim to source sentence and link, question box |
| E5.3 | Corrections view | P0 | M3 | Draft versus sources list from stored corrections |
| E5.4 | Timeline for pinned stories | P1 | M3 | Dated events, each linked to its source |
| E5.5 | Build served by FastAPI | P0 | M2, again at M3 | Built files committed by the frontend teammate only; the app runs with Python alone |

### E6 Threads, timelines and questions (M3)

| ID | Sub-task | P | Track | Done when |
| --- | --- | --- | --- | --- |
| E6.1 | Thread matching | P1 | pipeline | Stories matched to threads and marked new or updated since a date |
| E6.2 | History backfill | P1 | pipeline | About 30 days of dated events per pinned story via web search, each with a source |
| E6.3 | Timeline updates per run | P1 | pipeline | The day's events added to pinned threads |
| E6.4 | Story questions | P1 | audio-setup | Answers only from stored source text, names sources, says when not covered, returns in one piece |

### E7 Desk health and track record (M3)

| ID | Sub-task | P | Track | Done when |
| --- | --- | --- | --- | --- |
| E7.1 | Health record and fallbacks | P1 | pipeline | Every fetch recorded; retry once, then web search for that outlet, then mark down with a reason |
| E7.2 | Outage switch and Reset | P1 | pipeline | Per-source simulated outage; single-source re-run; Reset restores the normal brief and undoes any replacement |
| E7.3 | Health panel and footer | P1 | frontend | Status, last fetch, fallback and track record per source; footer from the stored outage brief |
| E7.4 | Track record | P1 | pipeline | Per-run counts (fetched, kept, passed checking, used, failures), each article counted once; underperforming flag; weights in scoring are cut first |
| E7.5 | Replacement suggestion | P2 | audio-setup | Setup agent vets one replacement; Approve and Ignore card |

## Sub-tasks: E8 to E10

### E8 Audio and email (M3)

| ID | Sub-task | P | Track | Done when |
| --- | --- | --- | --- | --- |
| E8.1 | Script agent, speech and news anchor preset | P1 | audio-setup | Script written only from the checked brief; WAV clips joined; spoken AI-voice notice; anchor audio saved with the brief |
| E8.2 | 60-second exec preset | P1 | audio-setup | Numbers first, top three stories, brisk delivery; saved with the brief |
| E8.3 | Two-host podcast preset | P2 | audio-setup | Two voices from speaker-tagged segments, joined and saved |
| E8.4 | Email | P2 | frontend | Static HTML summary and link, sent once to a phone |
| E8.5 | Phone link | P2 | all | Cloudflare quick tunnel serves the app; the email links to it |

### E9 Demo readiness and submission (all)

| ID | Sub-task | P | Milestone | Done when |
| --- | --- | --- | --- | --- |
| E9.1 | Real-news run and stored briefs | P0 | M3 | Normal brief, outage brief and every built audio preset stored by 16:00 |
| E9.2 | Click-through test and fixes | P1 | M3 | webapp-testing pass; every visible button works or is hidden |
| E9.3 | Backup | P0 | M4 | Recorded run and screenshots saved |
| E9.4 | README, Codex log and trace | P0 | M4 | README with the checker pass rate; Codex log; trace screenshot |
| E9.5 | Submit and rehearse | P0 | M4 | Submitted by 16:30; three-minute and 90-second runs rehearsed; Reset tested |

### E10 Stretch (P2, any track, M3)

| ID | Sub-task | Done when |
| --- | --- | --- |
| E10.1 | Agreement across sources | Claims checked against every source in the story; "3 sources agree, 1 differs" shown |
| E10.2 | English gloss for Malay and Chinese quotes | Original sentence plus an English gloss in the claim view |
| E10.3 | Scheduled runs | An in-process scheduler runs the desk every few hours |
| E10.4 | Run time and cost | Each run records seconds and cost; shown in the footer |
| E10.5 | Brief in other languages | Brief and audio in Malay or Chinese on request |

## Instructions for the next agent

Create the board in this order, and show the full list for approval before creating anything.

1. **Read** `docs/design.md` and `docs/implementation-plan.md`. Where a sub-task table leaves out Track or Milestone, use the value in its epic heading.
2. **Confirm** the repository (owner/name) and the Project name with the user; check `gh auth status` and that the token has the `project` scope (`gh auth refresh -s project` if not).
3. **Preview:** print one table of every epic and sub-task with ID, title, priority, track, milestone and dependencies, plus the labels, milestones and Project fields to be created. Wait for the user's approval.
4. **Set up, skipping anything that exists:** labels, milestones, and the Project with Status, Priority and Track fields.
5. **Create issues:** each epic first, then its sub-tasks, each linked as a GitHub sub-issue of its epic (through `gh` if the installed version supports it, otherwise the GraphQL `addSubIssue` mutation). Fill every body with the issue template from Conventions, expanding "Done when" from these tables and the design, and add "Depends on" links once issue numbers exist.
6. **Add to the Project** with Status Todo and the matching Priority and Track.
7. **Never** write code, scaffold the app, or commit anything but docs; no code or snippets in issue bodies.
8. **Report** counts by priority and track, the board link, and anything skipped or uncertain.
