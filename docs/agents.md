# The AI agents

What each AI step does: its model, inputs, outputs and rules. These are specs, not prompts: Codex writes the prompts and code on the day. Field values come from the fixed-value table in AGENTS.md.

Every agent returns structured output, never free text, and works only from the inputs it is given.

## 1. Setup agent

- **Model:** gpt-6.2-sol, with web search
- **Input:** industry, company lens, regions, languages, roles; the candidate list in `docs/sources.md`
- **Output:**
  - Proposed desk: sources (name, feed address, type, language), watchlist (companies, customers, regulators), signals that count as news, exclusions
  - One scorecard row per source: reachable (loads, and robots.txt allows it), fresh (posted in the last 7 days, and how often), relevant (score on five recent articles), type, verdict (accept or reject) with a one-line reason
- **Rules:**
  - Never approve its own desk: a person approves the scorecard.
  - Mark vendor marketing as type `vendor`.
  - Replacement mode: when a source is down or underperforming, vet one candidate replacement the same way and return it for Approve or Ignore.

## 2. Relevance scorer

- **Model:** gpt-6-luna
- **Input:** one article (title, text or summary, source) and the desk's signals, watchlist and exclusions
- **Output:** score from 0 to 10; if below the threshold, a drop reason (off-topic, sponsored, vendor PR, duplicate)
- **Rule:** drop reasons feed the "Left out today" list, so keep them short and specific.

## 3. Story grouper

- **Model:** gpt-6-luna
- **Input:** titles and first paragraphs of the kept articles
- **Output:** stories, each a list of article IDs about the same event
- **Rule:** one story per event, however many outlets covered it.

## 4. Thread matcher

- **Model:** gpt-6-luna
- **Input:** a new story and the existing threads (title plus latest events)
- **Output:** the matching thread ID or none; status `new` or `updated`

## 5. Writer

- **Model:** gpt-6.1-terra
- **Input:** the day's stories with their articles' numbered sentences, the company lens and the roles
- **Output, per story:**
  - Headline
  - Summary sentences, each listing its factual claims and the article IDs it relied on
  - One "why it matters" line per role (Analysis)
- **Output, per brief:** three meeting talking points (Analysis); a quiet-day flag when too few stories pass the threshold
- **Rules:**
  - Only facts found in the given articles. Every factual sentence cites its articles.
  - At most five stories.
  - "Why it matters" and talking points are interpretation and are never counted as claims.
  - The writer doesn't set the story label: code sets it from the evidence.

## 6. Claim checker

- **Model:** gpt-6.2-sol
- **Input:** one story's claims and one cited source's numbered sentences (one call per story and source)
- **Output, per claim:** verdict; the sentence numbers relied on; a short reason; for `contradicted`, what the source says instead
- **Rules:**
  - Judge only against the given text. No outside knowledge, no web search.
  - When unsure, return `not_in_source`.
  - Sources may be Malay or Chinese: quote sentence numbers from the original text.

## 7. Repairer

- **Model:** gpt-6.1-terra
- **Input:** a `contradicted` claim, the checker's reason and the cited sentences
- **Output:** the corrected claim
- **Rule:** one repair, then one more check. No second loop. Every change is stored as before and after for Corrections.

## 8. Timeline extractor

- **Model:** gpt-6-luna
- **Input:** a pinned story's articles, or web-search results for its last 30 days
- **Output:** dated events, each with a one-line description and its source
- **Rule:** only dates stated in a source; no estimated dates.

## 9. Script agent and speech

- **Models:** gpt-6.1-terra for the script; gpt-4o-mini-tts for speech
- **Input:** the stored, checked brief and a preset
- **Output:** speaker-tagged segments, each under 4,096 characters, split at sentence breaks
- **Rules:**
  - Facts exactly as the brief states them; personality only in openings and transitions.
  - Every file opens with a spoken note that the voice is AI-generated.
  - Generic personas only: never imitate a real person.

| Preset | Script style | Voices and delivery |
| --- | --- | --- |
| `anchor` (default) | Headline first, one story at a time, why it matters at the end of each | cedar: measured, authoritative, crisp, steady pace |
| `exec60` | Numbers first, top three stories only, no small talk | cedar: brisk, speed about 1.15 |
| `podcast` | One host asks, the other explains; short banter only between stories | marin: curious and warm; cedar: calm analyst |

## 10. Story questions

- **Model:** gpt-6.1-terra
- **Input:** a question and that story's stored source text
- **Output:** an answer naming the sources it used
- **Rules:**
  - Answer only from the stored text. If the sources don't cover it, say so.
  - The claim checker verifies each drafted statement against its own cited sentences and applies the quote and number checks. Readers see supported statements and their checked passages. A partial answer identifies the gap.
- Return the whole answer at once, not streamed.

## Code checks (not AI)

- **Quote check:** the sentence numbers a checker cites must exist in that article.
- **Number check:** every number, amount and date in a claim must appear in the cited sentences, allowing format differences ("200MW" vs "200 MW", "RM1.2bil" vs "RM1.2 billion"). A mismatch makes the claim `contradicted`, whatever the model said.
- **Labels:**
  - `confirmed`: backed by a `primary` source with `full_text`
  - `reported`: press with `full_text` checked
  - `unconfirmed`: a single secondary source, or only `summary_only` or `web_search` evidence
- **Plant-an-error switch:** a labelled test switch that changes one number in one draft before checking.
