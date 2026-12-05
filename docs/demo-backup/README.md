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

These captures use the repository’s sample brief and the frontend at commit `5fed43c`. The outage replay used the demo controls with an empty outlet-search response. The setup capture shows the filled form before research. The brief and corrections are sample material assembled from reporting on different dates.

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

The three-minute recording still needs the real stored desk, briefs and audio from #54. Capture each final beat against that build, including the opening, delivery on the phone and closing desk switch when available. Keep the recording and final images together on the presentation laptop and verify playback with Wi-Fi off.
