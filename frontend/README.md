# Frontend brief contract

Run `uv sync` from the repository root and `npm ci` from `frontend/` to install the locked dependencies.

From `frontend/`, run **`npm run types:generate`** after an API schema change. Commit the resulting `src/lib/api.d.ts` with the change. The generator uses the repository’s Python environment to export the FastAPI schema in memory. It runs offline without starting a server.

Run `npm run types:check` to check the committed declarations for drift and type-check the page. From the repository root, `uv run pytest` checks the stored sample against the Python model, including fields with defaults.

## Open the sample

From the repository root, run `uv run python -m backend.load_sample`, then `uv run uvicorn backend.main:app`. In a second terminal, run `npm run dev` from `frontend/` and open the address Vite prints. The page reads the current snapshot from `/desks/sample-data-centres/brief` through Vite’s proxy.
