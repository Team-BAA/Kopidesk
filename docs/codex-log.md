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
