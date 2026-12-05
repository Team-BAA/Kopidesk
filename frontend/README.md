# Frontend brief contract

Run `uv sync` from the repository root and `npm ci` from `frontend/` to install the locked dependencies.

From `frontend/`, run **`npm run types:generate`** after an API schema change. Commit the resulting `src/lib/api.d.ts` with the change. The generator uses the repository’s Python environment to export the FastAPI schema in memory. It runs offline without starting a server.

Run `npm run types:check` to check the committed declarations for drift and type-check the page. From the repository root, `uv run pytest` checks the stored sample against the Python model, including fields with defaults.

## Open the sample

From the repository root, run `uv run python -m backend.load_sample`, then `uv run uvicorn backend.main:app`. In a second terminal, run `npm run dev` from `frontend/` and open the address Vite prints. The page reads the current snapshot from `/desks/sample-data-centres/brief` through Vite’s proxy.

## Desk setup

After running `uv run python -m backend.daily_run DESK_ID` for an approved desk, open
`/?desk=DESK_ID` to read its stored edition. With fewer than two qualifying stories,
the edition shows a quiet-day notice. With zero stories it has no talking points.

Open `/setup` to build a desk. After source research, the address contains the saved draft ID. Reopening it reads the stored scorecard. **Resume source checks** retries remaining candidates, and **Approve desk** saves the accepted feeds. **Use stored demo desk** opens the backup saved during #15.

For a FastAPI rehearsal, run `npm run build` in `frontend/` and start the API. The frontend build owner commits the generated files for the Python-only demo laptop. To hide desk setup for the freeze, build with `VITE_ENABLE_DESK_SETUP=false`.
