# Presenter backup

## Rehearsal files

Copy this folder to the presentation laptop before disconnecting. Play the [90-second captioned walkthrough](rehearsal/90-second-walkthrough.mp4) in a local video player. It follows the sample desk from setup to a source outage and Reset. The cut is silent so the presenter can speak over it. Open the PDF in a local viewer to read the full five-story executive sample. Open the numbered PNGs in the laptop’s image viewer for the corresponding demo beats.

| Beat | File | What to point out |
| --- | --- | --- |
| 2 · Build a desk | [Setup](rehearsal/02-desk-setup.png) | The manager selects the industry, operating regions, languages and reader roles. |
| 3 · Read the brief | [Brief](rehearsal/03-brief.png) · [Full sample PDF](rehearsal/executive-brief.pdf) | Nine articles became five stories. The first story shows its sources, checked claim count and executive interpretation. |
| 4 · Inspect a correction | [Corrections](rehearsal/04-corrections.png) | Compare the draft IEA forecast year with the corrected year and quoted source. |
| 5 · Open a story | [Story timeline](rehearsal/05-story-timeline.png) | The dated outlet links distinguish the JHB1 plan from the later opening. |
| 6 · Break a source | [Source outage](rehearsal/06-source-outage.png) | The coverage footer identifies the affected outlet. The health panel shows it as down and records the fallback attempt. |
| 8 · Switch desks | [E-commerce close](rehearsal/08-second-desk.png) | The saved secondary desk shows the Malaysian marketplace licensing story and its audio player. |

The closing screenshot comes from the approved live edition in [PR #113](https://github.com/Team-BAA/Kopidesk/pull/113). The five data centre captures use the repository’s sample brief and the frontend at commit `5fed43c`. The outage replay used the demo controls with an empty outlet-search response. The setup capture shows the filled form before research. The brief and corrections are sample material assembled from reporting on different dates.

## Preloaded source agreement demo

For the six-minute Malaysia briefing, open a saved desk covering grid charges, land approvals and cooling water. Each story includes two corroborating articles and its numbered passages. [Load the prepared edition](../demo/malaysia-cross-check/README.md)

## Run the sample without internet

Prepare once while connected. From the checkout, install the Python dependencies with `uv sync`. From `frontend/`, run `npm ci` and `npm run build` to prepare the matching production assets on the presenter’s laptop.

With Wi-Fi off, use a separate rehearsal database to protect the presenter’s stored desk. From the repository root on macOS or Linux, run:

```sh
export KOPIDESK_DB="$PWD/rehearsal-sample.sqlite3"
uv run --offline --no-sync python -m backend.load_sample
uv run --offline --no-sync uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [the local sample brief](http://127.0.0.1:8000/?desk=sample-data-centres). Click a headline or change the reader role. Both read the saved edition. The PDF and images also open directly with the app stopped.

## Final recording

The team will record the final cut on the presentation laptop. [PR #112](https://github.com/Team-BAA/Kopidesk/pull/112) identifies the frozen Data Centres edition and its three stored WAVs. Prepare the approved build and its Python dependencies while connected. Open PowerShell at the repository root and use a working copy of the frozen database:

```powershell
$frozen = Join-Path $env:LOCALAPPDATA 'KopiDesk/Data-Centres-2026-12-05.sqlite3'
$pack = Join-Path $env:USERPROFILE ('Videos/KopiDesk-' + (Get-Date -Format yyyyMMdd-HHmmss))
New-Item -ItemType Directory -Path $pack | Out-Null
$env:KOPIDESK_DB = Join-Path $pack 'presentation.sqlite3'
Copy-Item -LiteralPath $frozen -Destination $env:KOPIDESK_DB
uv run --offline --no-sync uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

To include the closing desk, use the build from PR #113 and run `uv run --offline --no-sync python -m backend.load_ecommerce` against the same working database before starting the server.

Open the [stored Data Centres brief](http://127.0.0.1:8000/?desk=26554a8a-14c1-481b-b052-f68489975116). The normal edition has five stories. Check that News anchor, 60-second executive brief and Podcast each play before recording.

| Time | Capture |
| --- | --- |
| 0:00–0:20 | Introduce the Malaysian data centre HoD walking into a meeting in ten minutes. |
| 0:20–0:50 | Show the desk setup and its stored, approved sources. |
| 0:50–1:30 | Read the normal brief. Show the funnel, change reader role and point to the checked-claim count. |
| 1:30–1:50 | Show the stored Hazelmere test correction. Point to the change from 5–1 back to 4–1. |
| 1:50–2:10 | Open one story, its sources and timeline. Use a previously captured question response if presenting offline. |
| 2:10–2:40 | Activate the stored W.Media outage, show the coverage gap and Reset. |
| 2:40–2:50 | Show delivery on the phone and play a few seconds of the stored audio. |
| 2:50–3:00 | Switch to the optional second desk if installed, then close on what the manager can take into the meeting. |

On Windows 11, use Snipping Tool’s **Record** mode to capture the browser. Enable system audio, and microphone audio if narrating. Save the MP4 and a PNG of each beat into the same Videos folder as the working database. Play the saved MP4 locally with Wi-Fi off, seek to the audio beat, and reopen the brief to check the offline handoff. The PNGs and short movie above remain available for immediate rehearsal.
