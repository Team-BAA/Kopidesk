# Demo click-through · 5 December 2026

Playwright exercised the FastAPI-served production bundle built from `84d1b32` with the section-link fix in `5dc5ddd`. The run used headless Chromium at 1280 × 800 and 320 × 720, the five-story sample, and a temporary SQLite database. Research, vetting, question answers and outlet search used offline responses. Playback used short synthetic WAVs stored through the audio store.

| Surface | Verified in the browser |
| --- | --- |
| Brief and stories | All three role switches showed the corresponding stored analysis. All five story links opened, survived reload, and returned to the desk. Expanding claims showed the cited passages. Excerpt-only evidence stayed unchecked. |
| Pinned timeline | The card link focused the timeline heading. Both events appeared in date order with source links. |
| Questions and Corrections | Covered answers displayed stored passages. An uncovered question displayed the coverage gap. Both sample corrections showed their saved before and after wording or removal. |
| Section navigation | With a delayed brief response, opening each of Corrections, Talking points, Left out today and Source health from a fresh document scrolled to and focused the target. Source health expanded on direct entry. |
| Source health | The seven source rows showed stored status. The disclosure worked with the keyboard and the mobile layout fit at 320px. |
| Audio | The empty sample hid the player. After seeding three WAVs, native keyboard playback started and paused. Switching anchor, executive and podcast loaded the selected duration and preserved playing or paused state. |
| Setup and scorecard | Tested validation, Build desk, source vetting, approval and reload. Tested the missing-backup message, opening a saved backup, returning to setup and reopening its stored scorecard. |
| Outage and Reset | Playwright sent the three demo API actions. The open page showed the prepared outage footer, updated the selected source to Down after its rerun, and restored the normal footer and OK status after Reset. The document stayed loaded throughout. |

The browser made only local requests and reported no uncaught JavaScript errors. The production build succeeded and all 226 offline backend tests passed.

## Fix verified

Talking points and Left out today landed at the top of the page when the URL fragment arrived before the stored brief. The brief now restores focus and scroll after rendering either target. The repeat pass also verified the existing Corrections and Source health links.

For the offline backup rehearsal, follow [Restore and play the offline sample](../frontend/README.md#restore-and-play-the-offline-sample).

## Presenter controls on the frozen edition · #124

On the presentation laptop and the teammate’s phone, open the running app at `/?desk=26554a8a-14c1-481b-b052-f68489975116&presenter=1`. Use the Cloudflare tunnel origin on the phone. Both presenter pages follow the same desk selection, refreshing about every five seconds while visible. Anyone with access to the app can enable this mode. Ordinary brief links hide the controls, and links to a specific stored brief keep their original edition.

1. Click **Simulate W.Media outage**, then **Rerun W.Media**. Open **Source health** to inspect the row and coverage footer. Click **Reset to normal brief**.
2. Click **Plant an error**, then **Inspect correction**. The saved Hazelmere test changes the draft vote to 5–1 and shows the verified repair to 4–1. Either presenter can click **Reset to normal brief**.

Two separate Chromium sessions exercised these controls through FastAPI on a working copy of the frozen database. The outlet search returned an offline fixture. Reset was available after a failed rerun and a failed replacement lookup. Both resets restored the original normal brief. The final full-page interface review and listening check with the demo recordings remain under #55.
