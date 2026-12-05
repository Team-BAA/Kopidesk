# AGENTS.md: Industry Desk (working name)

Rules for every coding agent in this repo (Codex for coding and code review; Claude Code reads this through CLAUDE.md).
Commit this file at 10:00 on 5 December, and fill in the items marked TO CONFIRM.

## About

A daily industry brief written by agents, which a manager can forward without checking: under five minutes to read or hear, every factual claim checked against its sources, and honest about what it couldn't check. The demo desk covers the data centre industry for a fictional operator, using public sources only.

- Design: `docs/design.md`
- Tasks: `docs/implementation-plan.md` and the GitHub issues
- What each AI agent does: `docs/agents.md`

## Layout (TO CONFIRM at 10:00)

- `backend/`: FastAPI app, pipeline, agents, SQLite storage (Python, managed with uv)
- `backend/tests/`: pytest
- `backend/static/`: built frontend files, committed by the frontend teammate only
- `frontend/`: React, Vite, Tailwind, shadcn/ui
- `docs/`: design, plan, agents, sources, checker cases, demo script, Codex log

## Commands (TO CONFIRM at 10:00)

- Install: `uv sync`
- Run the API: `uv run uvicorn <module>:app --reload`
- Tests: `uv run pytest`
- Frontend (laptops with Node only): `npm install`, `npm run dev`, `npm run build`

## Working rules

- The design and plan are approved. Don't brainstorm or re-plan: implement the assigned issue, and nothing outside it.
- One issue per task. Finish with a pull request that says `Closes #<n>` and lists what you checked.
- The stored brief is the contract between the pipeline, the page, the email and the audio. Don't change its shape without updating the models, the sample brief and the tests in the same pull request.
- The page only reads stored briefs. Never run the pipeline on page load.
- Test-first only for the stored-brief contract and the claim checker. Tests use stored sample data: never live OpenAI, web or feed calls.
- Models: `gpt-6-luna` for scoring, grouping, thread matching and timelines; `gpt-6.1-terra` for writing, scripts and questions; `gpt-6.2-sol` for the claim checker and the setup agent; `gpt-4o-mini-tts` for speech. Don't change models without asking.
- Keys live in `.env`, which is never committed. `.env.example` lists the variable names.
- The backend must run with Python alone: nothing that needs Node.
- Prefer the standard library and existing dependencies. Explain any new dependency in the pull request.
- Keep changes small. No refactors outside the issue.

## Fixed values

Store these exactly as written; the page maps them to display names. These are not confirmed, leave them as TBD in the issues.

| Field | Values |
| --- | --- |
| Claim verdict | `supported`, `contradicted`, `not_in_source` |
| Story label | `confirmed`, `reported`, `unconfirmed` |
| Source read depth | `full_text`, `summary_only`, `web_search` |
| Source type | `primary`, `trade`, `general`, `vendor` |
| Source status | `ok`, `degraded`, `down` |
| Story status | `new`, `updated` |
| Role | `executive`, `finance`, `sales` |
| Language | `en`, `ms`, `zh` |
| Audio preset | `anchor`, `exec60`, `podcast` |

## Review guidelines

Flag these, most important first:

1. Anything that could show an unchecked or unsupported claim as checked, or that weakens the quote check or the number check.
2. Changes to the stored-brief shape without matching updates to the models, the sample brief and the tests.
3. Values outside the fixed sets above.
4. Live API, web or feed calls in tests; keys or secrets in code.
5. Anything that makes the page depend on a live pipeline run, or breaks the demo controls: simulate outage, Reset, plant-an-error.
6. Audio scripts that change facts from the brief, or lack the spoken AI-voice notice.

Skip style nitpicks and naming preferences: speed matters more today.
