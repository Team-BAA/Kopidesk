# Frontend brief contract

Run `uv sync` from the repository root and `npm ci` from `frontend/` to install the locked dependencies.

From `frontend/`, run **`npm run types:generate`** after an API schema change. Commit the resulting `src/lib/api.d.ts` with the change. The generator uses the repository’s Python environment to export the FastAPI schema in memory. It runs offline without starting a server.

Run `npm run types:check` to check the committed declarations for drift and type-check the page. From the repository root, `uv run pytest` checks the stored sample against the Python model, including fields with defaults.

## Open the sample

From the repository root, run `uv run python -m backend.load_sample`, then `uv run uvicorn backend.main:app`. In a second terminal, run `npm run dev` from `frontend/` and open the address Vite prints. The page reads the current snapshot from `/desks/sample-data-centres/brief` through Vite’s proxy.

### Restore and play the offline sample

The sample loader fills in missing rows. Re-running it on a prepared database preserves the saved edition and its recordings. To try a revised sample fixture, point the loader at a fresh database. A newly seeded database contains the text fixture only. For offline audio, use a backup of the SQLite database in which the sample recordings were prepared.

1. With the demo app stopped, copy the prepared database backup to a separate working file. Point `KOPIDESK_DB` at the working copy in the terminal that will start FastAPI. In PowerShell, for example, use `$env:KOPIDESK_DB = "C:\KopiDesk\rehearsal.sqlite3"`.
2. From the repository root, run `uv run --offline python -m backend.load_sample`, then `uv run --offline uvicorn backend.main:app`. Offline startup assumes the Python dependencies are installed and the frontend bundle is built.
3. Open `http://127.0.0.1:8000/?desk=sample-data-centres&brief=sample-2026-12-05`. Choose a saved audio edition and press Play with Wi-Fi off. The WAVs are served from the working database.
4. For a backup pack with the real data centre desk, use that desk’s own link for the final rehearsal. The [demo click-through](../docs/demo-click-through.md) lists the presentation checks.

## Send a brief by email

On the brief page, choose **Send email**, enter one recipient address, then choose **Send brief**. Anyone with access to the desk can send the displayed language. Each edition and language can be sent once per recipient. The public form shares an allowance of 30 submissions per rolling hour across desks.

Start the API with `uv run --env-file .env uvicorn backend.main:app` to load `RESEND_API_KEY`, `KOPIDESK_EMAIL_FROM` (a verified sender), and `KOPIDESK_PUBLIC_URL` (the public app origin). The CLI uses `KOPIDESK_EMAIL_TO` for its default recipient. Acceptance confirms submission to Resend. Check the provider logs for inbox delivery or an uncertain result.

## Desk setup

After running `uv run python -m backend.daily_run DESK_ID` for an approved desk, open
`/?desk=DESK_ID` to read its stored edition. With fewer than two qualifying stories,
the edition shows a quiet-day notice. With zero stories it has no talking points.

Open `/setup` to build a desk. After source research, the address contains the saved draft ID. Reopening it reads the stored scorecard. **Resume source checks** retries remaining candidates, and **Approve desk** saves the accepted feeds. **Use stored demo desk** opens the backup saved during #15.

For a FastAPI rehearsal, run `npm run build` in `frontend/` and start the API. The frontend build owner commits the generated files for the Python-only demo laptop. To hide desk setup for the freeze, build with `VITE_ENABLE_DESK_SETUP=false`.
