# Malaysia data centre briefing for a six-minute demo

Open one page for a Malaysian head of operations walking into a capacity meeting. It contains ten distinct stories, 20 linked articles from 11 publishers, and three British English recordings. All passages, meeting questions and audio are stored in the database. Playback and evidence browsing work offline.

## Start on the presentation laptop

From the repository root, with KopiDesk and its dependencies already installed, run these commands in PowerShell. The first makes a separate stage copy of [the preloaded database](edition.sqlite3). Choose an unused filename if that file already exists.

```powershell
[IO.File]::Copy((Resolve-Path .\docs\demo\malaysia-cross-check\edition.sqlite3).Path, (Join-Path $PWD "malaysia-ten-stage.sqlite3"))
$env:KOPIDESK_DB = (Resolve-Path .\malaysia-ten-stage.sqlite3).Path
uv run --offline --no-sync uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open the **ten-story edition** directly. Select **60-second exec** beneath the header, then press **Play**. The single voice choice appears as **Original** in the player and uses the prerecorded British voice. [Open the ten-story edition on the presentation laptop](http://127.0.0.1:8000/?desk=malaysia-dc-evidence&brief=malaysia-dc-2026-12-05-ten)

| Audio mode | Duration | Coverage |
|---|---:|---|
| 60-second exec | 1:00 | Grid connection charges, the Johor land deal and cooling water, each with a meeting question |
| News anchor | 2:06 | The headline, evidence label and a second checked fact for all ten stories |
| Podcast | 2:59 | A British host asks ten meeting questions and a second British voice gives the evidence for each |

## Add the pack to an existing database

With this revision of the repo on the laptop, use the same `KOPIDESK_DB` value as your running app and run the loader from the root. It imports the two editions and their audio. Existing desks and recordings are preserved. The original three-story bookmark also gains the executive recording.

```sh
uv run --offline --no-sync python -m backend.load_malaysia_demo
```

If the page shows **3 stories**, open the ten-story link above. If it shows **No audio for this brief**, confirm that the server and loader use the same database file, then reopen the printed link. The old pack downloaded before this change contains no recordings.

## Six minutes on stage

| Time | Action |
|---|---|
| 0:00–1:15 | Open the ten-story edition, introduce the HoD’s meeting, select **60-second exec** and play it. |
| 1:15–2:45 | Select **Finance**. Open **2 sources agree, 0 differ** on grid charges. Show the passages behind the price per kilowatt and the renewable requirement. |
| 2:45–4:15 | Open the Johor land sale. Show the filing and the article, then ask which handover date depends on utility confirmation. |
| 4:15–5:30 | Choose one of the remaining stories for a follow-up. The chip-importer story works for procurement and the SALAM cable story works for network resilience. |
| 5:30–6:00 | Return to the talking points and close. |

## Evidence and meeting questions

This is a retrospective prepared on 5 December 2026. The dates below are the publication dates in 2026. Each story has two factual claims. An editor compared both claims against both publications, and replayed KopiDesk’s citation and number checks on all 40 assessments. The agreement count shows that two publishers support the wording. For example, a public filing and a newspaper covering that filing share one underlying disclosure.

| Story | Date | What the HoD can ask | Sources |
|---|---|---|---|
| Grid connection charges | 3–4 Dec | Which tariff is in the next hall’s connection offer? | [Bernama](https://bernama.com/tv/news.php?id=2643470) · [Malay Mail](https://www.malaymail.com/news/malaysia/2026/12/04/digital-ministry-malaysias-rm3857b-data-centre-boom-draws-7pc-of-peninsulas-electricity-supply/245836) |
| Johor land sale | 2 Dec | Which customer handovers depend on written power confirmation? | [Crescendo Corporation (Bursa filing via KLSE Screener)](https://cdn.klsescreener.com/v2/announcements/view/11714577) · [The Edge Malaysia](https://theedgemalaysia.com/node/828218) |
| Johor water allocation | 20 Nov | How much headroom does our site have on a hot day? | [The Star](https://www.thestar.com.my/news/nation/2026/11/20/data-centres-use-just-over-1-of-johor039s-treated-water-output-state-assembly-told) · [Malay Mail](https://www.malaymail.com/news/malaysia/2026/11/20/johor-data-centres-water-usage-is-just-over-1pc-of-states-treated-water-production-says-exco/244057) |
| Nvidia chip importers | 1 Dec | Who can document the importer and intended end customer for each GPU shipment? | [Reuters (via CNA)](https://www.channelnewsasia.com/asia/malaysia-asks-us-names-firms-import-nvidia-chips-6595596) · [The Star](https://www.thestar.com.my/news/nation/2026/12/01/us-must-list-nvidia-chip-importers-in-m039sia-to-help-monitor-export-restrictions-says-minister) |
| SALAM submarine cable | 17 Nov | Which of our existing carriers use independent physical routes? | [Telekom Malaysia (Bursa filing)](https://tm.listedcompany.com/news.html/id/2635312) · [The Star](https://www.thestar.com.my/business/business-news/2026/11/17/tm-receives-usp-notification-of-approval-for-salam-submarine-cable-project) |
| Kempas cooling plant | 5 Nov | How long can the next hall run if its primary water supply fails? | [DayOne](https://dayonedc.com/headliners/dayone-expands-water-infrastructure-to-advance-johors-sustainable-growth) · [The Star](https://www.thestar.com.my/news/nation/2026/11/05/johor-govt-mulls-treating-surplus-water-from-data-centre-ops-for-public-consumption) |
| Google campus plans | 4 Nov | Which critical shifts would be hardest to cover if hiring accelerates? | [Google Malaysia](https://blog.google/intl/en-my/company-news/inside-google/google-investment-malaysia-digital-infrastructure-november-2026/) · [Malay Mail](https://www.malaymail.com/news/malaysia/2026/11/04/google-commits-additional-us15b-to-malaysia-data-centre-expansion-over-two-years-projects-37000-jobs-as-anwar-hails-investment/241985) |
| Utility approvals | 28 Oct | Which sites have written water and power confirmation? | [Bernama](https://bernama.com/tv/news.php?id=2626853) · [The Edge Malaysia](https://theedgemalaysia.com/node/823645) |
| Local content reporting | 14–15 Oct | Can we substantiate the local share of our purchases before the next report? | [Bernama](https://www.bernama.com/en/region/news.php?id=2620497) · [The Star](https://www.thestar.com.my/news/nation/2026/10/15/27-data-centre-projects-worth-rm22597bil-approved-under-task-force-says-digital-ministry) |
| AirTrunk capacity plans | 30 Apr | How much competing capacity has an actual energisation date? | [AirTrunk](https://airtrunk.com/airtrunk-doubles-down-in-malaysia-with-two-new-hyperscale-campuses-in-johor-bahru/) · [Data Center Dynamics](https://www.datacenterdynamics.com/en/news/airtrunk-to-develop-280mw-of-data-center-capacity-in-johor-malaysia/) |

## Optional live preparation

With an OpenAI credential configured, this command runs the production checker on the frozen passages. It saves a separate edition if every claim passes against both articles, then records a new executive bulletin. The anchor and podcast recordings carry over. A retry can reuse the saved checks. Use the exact edition path the command prints.

```sh
uv run python -m backend.load_malaysia_demo --prepare-live
```

The distributed demo voices were prerecorded with Piper’s British English VCTK model, using speakers p225 and p226. The recordings open with a spoken AI-voice notice. KopiDesk’s daily pipeline continues to use its configured OpenAI speech model. The [voice model card](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_GB/vctk/medium/MODEL_CARD) credits the [VCTK 0.92 corpus by Yamagishi, Veaux and MacDonald](https://datashare.ed.ac.uk/handle/10283/3443), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
