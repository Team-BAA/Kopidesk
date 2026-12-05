# Malaysia data centre briefing for a six-minute demo

The presenter is a Malaysian data centre operations head walking into a capacity-planning meeting. The prepared desk covers three decisions with six short, linked article excerpts. Each of its six factual claims has support from two distinct publishers. Both reports in a pair cover the same disclosure. The counts describe agreement on what was reported.

## Open the preloaded database on the presentation laptop

With the repository and Python dependencies already installed, copy [the ready SQLite database](edition.sqlite3) to `malaysia-stage.sqlite3` in the repository root. From PowerShell there, run:

```powershell
$env:KOPIDESK_DB = (Resolve-Path .\malaysia-stage.sqlite3).Path
uv run --offline --no-sync uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [the six-minute briefing](http://127.0.0.1:8000/?desk=malaysia-dc-evidence&brief=malaysia-dc-2026-12-05). This database contains the source-reading demo. Use the loader below to put it alongside the other desks in your existing demo database.

## Add the briefing to your existing database

From the repository root, use the same `KOPIDESK_DB` setting as the app. With the project’s Python dependencies already installed, run once on the presentation computer:

```sh
uv run --offline --no-sync python -m backend.load_malaysia_demo
```

The loader adds a separate desk and prints the exact edition path. Start FastAPI if needed:

```sh
uv run --offline --no-sync uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open the printed path on your local server. The prepared edition is also available from the desk switcher. On the projector, select **Finance** and click **2 sources agree, 0 differ** under the first story. The source names, verdicts and quotations are available locally. [Open the prepared edition](http://127.0.0.1:8000/?desk=malaysia-dc-evidence&brief=malaysia-dc-2026-12-05)

The bundled edition was assembled from editorially reviewed passages. KopiDesk’s citation and number checks were replayed on every claim–article pair. The coverage footer identifies how the edition was prepared. All six excerpts came from the full article or company filing. The desk contains frozen article links for this rehearsal.

## Prepare production checks and executive audio

While connected, with the app’s OpenAI key configured, the presenter can run:

```sh
uv run python -m backend.load_malaysia_demo --prepare-live
```

This sends the frozen passages through the same checker used on a daily run. It saves a separate edition only if every pair passes, then records the 60-second executive preset. A retry reuses the saved checks and available recording. Bookmark the exact path the command prints. The default offline loader also selects that edition once it exists. [Open the model-checked edition after preparation](http://127.0.0.1:8000/?desk=malaysia-dc-evidence&brief=malaysia-dc-2026-12-05-checked)

## What to show on stage

| Time | Action and meeting question |
|---|---|
| 0:00–1:00 | Open the saved brief. Introduce the HoD’s meeting and switch to Finance. If prepared, play a short clip from the executive recording. |
| 1:00–2:30 | Open the grid story’s agreement count. Show both passages reporting RM89.64 per kW and the 30% renewable requirement. Ask which rate is in the next hall’s connection offer. |
| 2:30–4:00 | Open the land story. Compare the filing and the news report on the 9 June 2027 deadline for sale conditions. Ask which customer commitments depend on written power confirmation. |
| 4:00–5:00 | Open the water story. The two reports give a statewide figure for 19 centres. Ask facilities for the individual site’s approved allocation and peak draw. |
| 5:00–6:00 | Return to the saved talking points and close, with time for questions. |

## Source pairs

| Story | Publication dates | Underlying disclosure and the two articles |
|---|---|---|
| Grid connection | 3–4 Dec 2026 | Digital Ministry written parliamentary reply. The Malay Mail link is its separately bylined report. [Bernama](https://bernama.com/tv/news.php?id=2643470) · [Malay Mail](https://www.malaymail.com/news/malaysia/2026/12/04/digital-ministry-malaysias-rm3857b-data-centre-boom-draws-7pc-of-peninsulas-electricity-supply/245836) |
| Johor land sale | 2 Dec 2026 | Company filing and The Edge’s coverage of it. KLSE Screener hosts the text of Crescendo’s filing. [Crescendo announcement](https://cdn.klsescreener.com/v2/announcements/view/11714577) · [The Edge Malaysia](https://theedgemalaysia.com/node/828218) |
| Johor water | 20 Nov 2026 | State assembly remarks reported by Venesa Devi and Ben Tan. [The Star](https://www.thestar.com.my/news/nation/2026/11/20/data-centres-use-just-over-1-of-johor039s-treated-water-output-state-assembly-told) · [Malay Mail](https://www.malaymail.com/news/malaysia/2026/11/20/johor-data-centres-water-usage-is-just-over-1pc-of-states-treated-water-production-says-exco/244057) |
