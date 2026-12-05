# Industry Desk: hackathon design

Nov 28, 2026 · @Adrian

Working name. Design for the Sea x OpenAI Regional Codex Hackathon, Malaysia, Saturday 5 December 2026.

## Intent

A daily industry brief, written by agents, that a manager can forward without checking: under five minutes to read or hear, every factual claim checked against its sources, and honest about what it couldn't check.

Industry news is scattered across trade press, local outlets in three languages and company announcements, buried in vendor PR and repeats. Managers find out what they missed when someone asks "did you see X?". The idea came from a manager at a data centre company who wanted a daily brief for the leadership team; the demo uses a fictional operator and public sources only.

**Why not ChatGPT Pulse:** Pulse is a personal feed. This is a shared team desk with vetted sources, visible checking and corrections, stories that carry over between days, and a desk that heals and improves itself.

## The event

Target: top five, decided at Round One straight after the 16:30 submission.

| Item | Detail |
| --- | --- |
| Venue | KL Convention Centre, Hall 8A, level 4. Registration closes 8:45 sharp |
| Schedule | Build 10:00 to 16:30 (working lunch 12:00); Round One 16:35; top-five final 19:00 |
| Criteria | Problem and solution fit; build quality ("we judge the product, not the pitch"); insight and originality; real-world value; build direction; use of Codex |
| Our directions | Autonomous and adaptive AI ("does it get better the more it runs?"); deep domain AI ("would an expert trust it?") |
| Credits | USD 100 Codex and USD 100 API per person; activation links the day before |
| Rules | Only code written on the day counts. All three members present all day |

## Design vs judging criteria

The weakest criterion is insight and originality, which the Corrections view is there to lift. Strengths are honest estimates, not predictions.

| Criterion | Strength | What carries it | Gap to close |
| --- | --- | --- | --- |
| Problem and solution fit | Medium-strong | A real request from a manager; a brief you can forward without checking | Say how it's done today, e.g. a hand-compiled digest or Google Alerts |
| Build quality | Depends on cuts | Stored briefs, fallbacks, outage demo, reset control | Judges may click around: every visible button must work; hide anything half-built |
| Insight and originality | Weakest | Corrections view: the desk checks and fixes its own claims | Lead the demo with self-checking, not with the brief |
| Real-world value | Medium | Clear who benefits | One real number about the current process |
| Build direction | Strong | Direction 1: self-healing desk, source track record. Direction 3: checking an expert can trust | None |
| Use of Codex | Medium, depends on the day | Codex-ready tasks, parallel work, a log | Show the task list and change count in the close |

## Goals and limits

**Goals:** a real end-to-end run on same-day news; checking you can see (claim counts, Corrections, source agreement, what was dropped); a demo that survives failure; a desk that improves with every run; visible Codex use.

**Out of scope:** login, multi-tenant hosting, mobile app, chat-app delivery, historical explainers, tone and design settings, vector database, production deployment, paywalled articles.

**Failure even if it works:** the brief states, or marks as checked, something its sources don't support · the demo depends on a live pipeline run · the pitch sounds like a summariser "for everyone" · employer or confidential data appears · anything built before the day is submitted.

## Users

- **Pitch protagonist:** a manager caught out by news they missed.
- **Roles (Claude's call):** Executive, Finance manager, Sales manager; each story has a "why it matters" line per role.
- **Company lens (Claude's call):** a fictional mid-size data centre operator with sites in Johor and Australia.
- **Open:** one real number on how leadership gets its news today. Ask the manager behind the original request.

## What the reader gets

```
Data Centre Desk | Sat 5 Dec | 5 stories | audio 3:10    [Executive | Finance | Sales]
Read 41 articles from 12 sources in 3 languages > 9 stories > 5 in the brief

1. [Headline]                         UPDATED since 1 Dec    REPORTED
   Two-line summary. [1][2][3]
   Why it matters (Finance): one line.                     ANALYSIS
   3 sources agree; 1 differs on the capacity figure
   4 of 4 claims checked against sources
   Timeline (6 events)  |  Ask about this story

Corrected before publishing (2) >
For Monday's meeting: three talking points                ANALYSIS
Left out today: 4 stories, with reasons >
Coverage: 11 of 12 sources OK. The Edge unavailable; 2 stories via web search (not checked)
```

- **Labels:** Confirmed (primary source), Reported (press, full text checked), Unconfirmed (single source, or summary or web search only).
- **Analysis tag** on "why it matters" lines and talking points: interpretation, so left out of the claim count.
- **Corrections:** each claim the checker fixed or removed, shown as draft vs sources (e.g. "300 MW" corrected to 200 MW per DCD and The Star). This is the originality moment: the desk catching its own mistakes.
- **Story view:** sources with language and how much was read, where they disagree, each claim with its supporting passage, a timeline for pinned stories, and questions answered only from stored source text.
- **Audio:** three presets, each pre-generated and switchable on the page: News anchor (default, one voice, two to three minutes), Two-host podcast, and 60-second exec. Labelled as an AI-generated voice.
- **Email:** a static summary and a link, sent once to a phone in the demo.
- **Health panel:** status, last fetch, fallback used and track record per source.

## How it works

The full flow is on the [build flow board](https://claude.ai/artifact/2E9BLj5BT9jWwo47UyYDqZ).

**Setup agent (once per desk):** proposes sources, a watchlist, signals and exclusions; vets each source (reachable, fresh, relevant on five sample articles, type) into a scorecard; a person approves; the desk config is saved. It runs live in the demo, with a desk built earlier as backup.

**Daily run:**

1. Fetch feeds from the last 24 to 48 hours.
2. Extract text; Crawl4AI for named JavaScript sites; else keep the feed summary ("summary only").
3. One web search per watchlist item to fill gaps ("web search").
4. Score relevance, weighted by source track record; keep drop reasons.
5. Group articles into stories.
6. Match stories to threads, marking new or updated.
7. Write the brief, per-role lines and talking points.
8. Check each factual claim against its cited sources in the original language, verify quotes and numbers in code, and store corrections (see Claim checking below).
9. Update pinned timelines.
10. Make the audio for each preset, and the email.
11. Save the brief and source health; update track records.

**Claim checking (step 8):** the writer must cite, the checker must quote, and plain code verifies the quotes and the numbers.

1. **Cite as you write.** The writer returns each headline and summary sentence with its factual claims and the source articles it used. Analysis lines are not claims.
2. **Numbered source text.** At extraction, code splits each article into numbered sentences.
3. **Check against cited sources only.** The checker (GPT-6.2 Sol, one call per story and source) returns Supported, Contradicted or Not in source for each claim, with the sentence numbers it relied on. No web search while checking.
4. **Code checks the checker.** Quote check: the cited sentences must exist in that article. Number check: every number, amount and date in the claim must appear in the quoted sentences, allowing format differences ("200MW" vs "200 MW", "RM1.2bil" vs "RM1.2 billion"); a mismatch counts as Contradicted whatever the model said.
5. **One repair pass.** Contradicted claims are rewritten from the source and checked once more; Not in source claims are removed unless another source in the story supports them. Every change is stored as before and after for Corrections.
6. **Labels follow evidence.** A claim backed only by a feed summary or web-search result shows as Unconfirmed, never as checked.

On the page: "4 of 4 claims checked" per story; clicking a claim shows the source sentence and link, with an English gloss for Malay or Chinese sources. A labelled **plant-an-error switch** changes a number in one draft before checking, so the Corrections moment works even if the writer makes no real mistakes on the day. Ten prepared test cases (true claims, wrong numbers, wrong dates, wrong companies, unsupported claims) run as a pytest file; the pass rate goes in the README and the close.

If behind, cut within checking: checking against every source in the story (keep cited sources only, drop the agreement line), then the English gloss. Never cut the quote check, number check, Corrections or the plant-an-error switch.

**Languages:** English, Malay and Chinese sources, checked in the original; the brief is in English.

**Audio presets:** a script agent turns the checked brief into speaker-tagged segments in the preset's style; each segment (cut at sentence breaks to stay under 4,096 characters) is spoken with its speaker's voice, instructions and speed, then the WAV clips are joined and saved with the brief.

| Preset | Script style | Voices and delivery |
| --- | --- | --- |
| News anchor (default) | Headline first, one story at a time, why it matters at the end of each | cedar: measured, authoritative, crisp, steady pace |
| Two-host podcast | One host asks, the other explains; short banter only between stories | marin: curious and warm; cedar: calm analyst |
| 60-second exec | Numbers first, top three stories only, no small talk | cedar: brisk, speed about 1.15 |

Rules for every preset: facts are read as the brief states them, with personality only in transitions; a spoken AI-voice notice opens each file; generic personas only, never impressions of real people. All three are generated before judging and switch instantly on the page.

**Outage demo:** a simulated-outage switch per source triggers retry, then web search for that outlet, then "down". The setup agent proposes a replacement for approval, and the footer records the gap. On stage only that source re-runs: the panel updates live, and the footer comes from a brief stored earlier with the source off. A Reset button restores everything.

**Threads:** two or three pinned stories, with 30 days of history gathered by web search on the day, so "updated since" works without past runs.

**Track record:** after each run, per source: articles fetched, kept, passed checking, used, and failures, each article counted once. The weight feeds scoring; persistent underperformers get a replacement proposal. Test runs from 12:30 build the record.

### Stored-brief contract

The pipeline saves each completed run in SQLite. The page, email and audio read the same stored brief, so a reader can follow a claim back to the evidence used on the day. Opening the page reads the latest normal brief for that desk. Each outage or planted-error run gets its own brief, and Reset returns the reader to the normal one.

| Record | What a saved run must preserve |
| --- | --- |
| Desk | The approved desk configuration and its pinned stories. Each brief belongs to one desk. |
| Brief | The run date and kind (normal, outage test or planted-error test), header and funnel counts (articles, sources, languages, grouped stories and published stories), ordered stories, left-out items with reasons, talking points, quiet-day flag and coverage footer. Keep the writer’s draft and each correction or removal, including the original wording and its outcome. Associate each generated audio file and its duration with the brief and preset it narrates. |
| Story | Headline, summary, evidence label, new or updated status and the date it was updated since, where applicable. Keep the per-role “why it matters” lines, source disagreements, claims and checked-claim counts. Each cited article retains its outlet, link, language, source type, read depth and the numbered sentences read on that run. |
| Claim | The factual wording and a verdict for each cited article, with the sentence numbers the checker relied on in that article. A reader can open the exact passage in the original language. Only supported claims that pass the full-text quote and number checks count as checked. Per-role lines and talking points are Analysis and sit outside both claim counts. |
| Thread | The stories covering the same development over time. A pinned story’s timeline preserves the dated events and source links available when its brief was saved. |
| Source health | Each source’s status and last fetch for the run, the fallback used and the reason for any gap. Preserve its track record of articles fetched, kept, passed by checking and used, with each article counted once per measure, plus failures. The coverage footer reflects that brief’s run. |

**Acceptance.** After the repo skeleton is ready, confirm the fixed values in AGENTS.md before writing the Pydantic models. Field names remain the builders’ choice. Write the SQLite round-trip test first using stored sample data and no live calls. Saving and loading must reproduce the brief, including its claim-to-sentence links, corrections and coverage. Saving either test kind must leave the desk’s normal brief available for Reset. [Issue #9](https://github.com/Team-BAA/Kopidesk/issues/9) · [Implementation plan, E1.2](implementation-plan.md#e1-foundations-and-contract-m1)

## Stack and tooling

Claude's calls unless marked as the team's. Models and prices checked on 30 November 2026.

| Layer | Choice |
| --- | --- |
| Pipeline and API | Python (team), FastAPI in place of Flask, [uv](https://github.com/astral-sh/uv) for environments and one lockfile |
| Contract | Pydantic models for the stored brief; TypeScript types generated from FastAPI's schema (e.g. openapi-typescript), so page and pipeline can't drift |
| Agents | [OpenAI Agents SDK](https://github.com/openai/openai-agents-python), called in a fixed order from plain Python; tracing on, with a custom span around web search |
| Models | GPT-6 Luna for scoring and grouping; GPT-6.1 Terra for writing; GPT-6.2 Sol for the claim checker and setup agent. Under USD 2 a run by rough estimate, so credits aren't the constraint; log cost per run |
| Ingestion | [feedparser](https://github.com/kurtmckee/feedparser), [trafilatura](https://github.com/adbar/trafilatura), [Crawl4AI](https://github.com/unclecode/crawl4ai) fallback (team); OpenAI web search, about USD 10 per 1,000 calls plus content tokens, and one call can trigger several billed sub-searches |
| Storage | SQLite |
| Scheduling (optional) | An in-process scheduler such as APScheduler, running the desk every few hours to back up "runs without oversight" |
| Audio | OpenAI Speech API, gpt-4o-mini-tts with voices cedar and marin (4,096 characters and 2,000 input tokens per request; retires 6 January 2027); WAV clips joined with Python's standard library, no ffmpeg needed |
| Frontend | React and Vite (team), Tailwind, [shadcn/ui](https://github.com/shadcn-ui/ui) Only the frontend teammate needs Node. They commit the built files to a fixed folder at the 12:30 and 15:00 checkpoints, and FastAPI serves them, so the backend teammate (corporate laptop, no Node) runs everything with Python alone. Only the frontend teammate commits that folder, to avoid merge conflicts. The demo runs from a laptop with Node. |
| Email (optional) | Gmail app password over SMTP, or any email API whose free tier is checked |
| Checker tests (optional) | pytest: ten checker cases with known answers, run against stored sample data (promptfoo dropped: it needs Node) |
| Phone link (optional) | Laptop plus a Cloudflare quick tunnel; check the submission rules |

**Codex workflow:** Codex cloud tasks in parallel from the GitHub board, and automatic Codex code review on every pull request (or `@codex review`), with review rules in AGENTS.md. Both use Codex credits. Cloud tests run on stored sample data, not live OpenAI or feed calls.

**Agent skills** (install before the day; on the corporate laptop use `$skill-installer` inside Codex, not `npx`):

| Skill | Who | What it's for |
| --- | --- | --- |
| OpenAI Docs (curated, `$skill-installer`) | Everyone | Codex checks official OpenAI docs for models, Agents SDK, web search and Speech API |
| [Superpowers](https://github.com/obra/superpowers) (Codex plugin) | Everyone | Plans tasks and runs them in parallel; the only workflow pack |
| Yeet (curated, `$skill-installer`) | Everyone | Stage, commit and open a pull request, which Codex then reviews |
| [frontend-design, webapp-testing](https://github.com/anthropics/skills) | Frontend | Distinctive UI; Playwright click-through before judging |
| [web-design-guidelines, react-best-practices](https://github.com/vercel-labs/agent-skills) | Frontend | Review pass at the 15:00 freeze |
| GitHub Fix CI (curated) | Optional | Only if pytest runs on every pull request |

Tests only for the contract and the checker. AGENTS.md (including code review rules) is written on the day.

**Demo exhibit:** one run's trace in the OpenAI Traces dashboard, showing each agent step.

## The demo (Round One)

Three minutes with a 90-second cut. The demo runs in the product; slides only open and close.

1. **Hook, 20 s:** the manager asked "did you see X?", where the idea came from, and the one real number about today's process.
2. **Build a desk, 30 s:** the setup agent builds and vets a desk live; switch to the desk built earlier if it runs slow.
3. **The brief, 40 s:** the read-to-brief funnel, claim checks, the role switch, what was left out.
4. **Corrections, 20 s:** plant a wrong number with the test switch, and show the checker catch it, quote the source and fix it, beside any real corrections from the day.
5. **One story, 20 s:** where sources differ, the timeline, one question answered.
6. **Break a source, 30 s:** simulate an outage; the health panel, the replacement, the footer; point to the track record column.
7. **Delivery, 10 s:** the email on a phone, and a few seconds of the podcast preset after the anchor.
8. **Close, 10 s:** switch to a second desk in the judges' own industry (Southeast Asian e-commerce, Claude's call), and say how Codex built it.

Backup: a recorded run, screenshots and a stored brief.

## How we use Codex

- Every board task is a Codex-ready spec: goal, inputs and outputs, and a done check.
- Parallel Codex cloud tasks per person, each opening a pull request that Codex reviews automatically; people review and integrate.
- Codex writes the contract tests first, so the parts fit.
- Log what Codex built and where we overrode it; show the task list and change count in the close.

## Shape of the day

&#91;embedded content: hackathon day plan · 5 phases, 3 gates\]

After 12:30 everything builds on a brief that already shows, so a late feature can be dropped without breaking the demo.

**Tracks** :

- **Frontend and presentation:** pages, Corrections, health panel, email, pitch.
- **Pipeline and agents:** daily run, checker, threads, track record.
- **Audio and agents support:** setup agent (starts first: it builds the desk on the day), audio, questions.

**Cut order if behind:** run cost → replacement suggestion → Crawl4AI → email → two-host podcast → live second desk → weights in ranking → timelines. Never cut checking and Corrections, the stored-brief rule, or the role switch.

## Before the day

Only code written on the day counts, so bring notes and accounts, not files to run.

- [ ] List 20 to 30 candidate sources, checked by hand, including two Malay and two Chinese outlets. If none read cleanly, use Crawl4AI or web search and drop "3 languages" from the pitch.
- [ ] Pick two or three pinned data centre stories.
- [ ] Redeem credits; set up an email sender; install cloudflared, uv, Python and Node, and Crawl4AI with its browser download; bring a phone hotspot.
- [ ] Connect a throwaway GitHub repo to Codex cloud, turn on automatic code review, and test one cloud task end to end.
- [ ] Build the GitHub board with Superpowers; install the skills; draft the opening and close.
- [ ] Check the corporate laptop: uv install, Codex works (standalone installer or Codex in the browser)
- [ ] Write the ten checker test cases as notes (source passage, claim, expected verdict); Codex turns them into the pytest file on the day.

**Left to the builders:** prompts, grouping, claim splitting, layout, field names, error handling, thresholds and weighting.

## Decisions so far

| Decision | Chosen | Why |
| --- | --- | --- |
| Direction | Industry desk, demoed on data centres (team) | One deep domain that carries to others |
| Core | News brief over plan-watch (team) | Keeps the core idea |
| Stand-out | Trust as the spine, light memory, role switch (Claude) | Answers "why not ChatGPT?" |
| Audience | Manager protagonist (Claude) | "Everyone" weakens problem framing |
| Ingestion | Feeds, extraction and web search, Crawl4AI fallback (team) | Fewer moving parts, dated items |
| Output | Page and email (Claude) | Email can't run questions or timelines |
| Hosting | Laptop plus tunnel (Claude) | Less setup; depends on submission rules |
| Improves over runs | Source track record (team) | Automatic, cheap, visible |
| Originality | Corrections view (Claude) | Lifts the weakest criterion |
| Extras | Outage demo, languages, quiet days, talking points, labels (team) | Agreed in planning |
| Audio | Three presets: news anchor, two-host podcast, 60-second exec (team) | Shows range; single-voice presets are cheap, the podcast is cut first if behind |
| Claim checking | Writer cites, checker quotes, code verifies quotes and numbers; plant-an-error switch (Claude) | Proves each claim rather than trusting the model; the demo moment works on any day |

Task breakdown for the GitHub board: Implementation plan
