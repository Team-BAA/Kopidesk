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
