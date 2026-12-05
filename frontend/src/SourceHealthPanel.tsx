import { Fragment, useEffect, useRef, useState } from "react"
import type { components } from "./lib/api"
import type { Brief } from "./lib/brief"


import { fallbackName, languages, sourceTypes, statuses } from "./lib/display"
import { Chip, ScorePill } from "./BriefChips"

const fetchTime = new Intl.DateTimeFormat("en-MY", {
  day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  timeZone: "Asia/Kuala_Lumpur",
})
const measures = [
  ["fetched", "Fetched"], ["kept", "Kept"], ["passed_checking", "Passed"],
  ["used", "Used"], ["failures", "Failures"],
] as const

type Review = components["schemas"]["ReplacementReview"]
type Card = Review["cards"][number]

function ReplacementCard({ card, busy, decide }: {
  card: Card, busy: boolean, decide: (decision: "approve" | "ignore") => void,
}) {
  if (card.state === "ignored") return null
  if (card.state === "approved") return <p role="status">Replaced by {card.candidate.name} in the desk.</p>
  const { score, candidate } = card
  const canApprove = score.verdict === "accept" && score.reachable && candidate.feed_address
  return <section className="replacement" aria-label={`Suggested replacement for ${card.original.name}`}>
    <h4>Suggested replacement · <a href={candidate.site}>{candidate.name}</a></h4>
    <p><ScorePill verdict={score.verdict} /> · {sourceTypes[score.source_type]} · {languages[candidate.language]}</p>
    <dl className="health-counts">
      <div><dt>Reachable</dt><dd>{score.reachable ? "Yes" : "No"}</dd></div>
      <div><dt>Fresh</dt><dd>{score.fresh == null ? "Unknown" : score.fresh ? "Yes" : "No"}</dd></div>
      <div><dt>Relevance</dt><dd>{score.relevance == null ? "Unassessed" : score.relevance + "/10"}</dd></div>
      <div><dt>Posts sampled</dt><dd>{score.sample_size}</dd></div>
    </dl>
    <p>{score.reason}</p>
    <button className="primary" disabled={busy || !canApprove} onClick={() => decide("approve")}>Approve</button>
    <button disabled={busy} onClick={() => decide("ignore")}>Ignore</button>
  </section>
}

export default function SourceHealthPanel({ brief, open, onBriefChange }: {
  brief: Brief, open: boolean, onBriefChange: (brief: Brief) => void,
}) {
  const sources = brief.source_health
  const base = "/desks/" + encodeURIComponent(brief.desk_id)
  const [review, setReview] = useState<Review | null>(null)
  const [error, setError] = useState("")
  const [loadingError, setLoadingError] = useState(false)
  const [busy, setBusy] = useState(false)
  const writing = useRef(false)
  const revision = useRef(0)
  // Follow the parent panel's stored-brief refresh. Opening the panel never runs research.
  useEffect(() => {
    // Replacement actions operate on the desk's current edition.
    if (!open || writing.current || new URLSearchParams(location.search).has("brief")) return
    const controller = new AbortController()
    const version = revision.current
    async function refresh() {
      const r = await fetch(base + "/replacements", { signal: controller.signal })
      if (!r.ok && r.status !== 404) throw new Error()
      const next = r.ok ? await r.json() as Review : null
      if (!controller.signal.aborted && version === revision.current) {
        setReview(brief.kind === "normal" && next?.scope !== "normal:" + brief.id ? null : next)
        setLoadingError(false)
      }
    }
    refresh().catch(() => { if (!controller.signal.aborted) setLoadingError(true) })
    return () => controller.abort()
  }, [base, brief, open])

  async function act(path: string, reset = false) {
    if (!review || writing.current) return
    writing.current = true
    revision.current++
    setBusy(true)
    setError("")
    try {
      const url = reset ? base + "/demo/reset" : base + "/replacements/" + path + "?scope=" + encodeURIComponent(review.scope)
      const r = await fetch(url, { method: "POST" })
      if (!r.ok) {
        const problem = await r.json().catch(() => ({}))
        throw new Error(typeof problem.detail === "string" ? problem.detail : "Replacement request failed.")
      }
      if (reset) onBriefChange(await r.json() as Brief)
      else setReview(await r.json() as Review)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Replacement request failed.")
    } finally {
      writing.current = false
      setBusy(false)
    }
  }
  if (!sources.length) return <p>No source health was recorded for this brief.</p>
  return <>
    {loadingError && <p role="status">Could not refresh replacement suggestions.</p>}
    {error && <p role="alert">{error}</p>}
    {busy && <p role="status">Updating source replacement…</p>}
    {brief.kind === "outage_test" && review && <fieldset className="demo-controls"><legend>Demo controls</legend>
      <button disabled={busy} onClick={() => act("", true)}>Reset outage demo</button></fieldset>}
    <table className="records health-table" aria-label="Source health and track record">
      <thead><tr>{["Source", "Status", "Last fetch", "Fallback", ...measures.map(([, label]) => label)].map(label =>
        <th scope="col" key={label}>{label}</th>)}</tr></thead>
      <tbody>{sources.map(source => {
        const card = review?.cards.find(c => c.original.id === source.source_id)
        const suggest = !card && review?.eligible.includes(source.source_id)
        const reason = source.status !== "ok" && source.reason
        return <Fragment key={source.source_id}><tr>
          <th scope="row">{source.outlet}{source.underperforming && <Chip tone="warn">Underperforming</Chip>}</th>
          <td data-label="Status"><Chip tone={source.status === "degraded" ? "warn" : source.status === "down" ? "bad" : "ok"}
            icon={{ ok: "✓", degraded: "!", down: "✗" }[source.status]}>{statuses[source.status]}</Chip></td>
          <td data-label="Last fetch">{source.last_fetch ? <time dateTime={source.last_fetch}>{fetchTime.format(new Date(source.last_fetch))} MYT</time> : "No fetch recorded"}
            {source.extractor && <small>{source.extractor === "crawl4ai" ? "Crawl4AI" : "trafilatura"}</small>}</td>
          <td data-label="Fallback" className={source.fallback ? "" : "empty-cell"}>{source.fallback ? fallbackName(source.fallback) : "—"}</td>
          {measures.map(([key, label]) => <td key={key} data-label={label}>{source.track_record[key]}</td>)}
        </tr>{(reason || (card && card.state !== "ignored") || suggest) && <tr className="detail-row"><td colSpan={9}>
          {reason && <p>{reason}</p>}
          {card ? <ReplacementCard card={card} busy={busy} decide={choice => act(card.id + "/" + choice)} />
            : suggest && <button disabled={busy}
                onClick={() => act(encodeURIComponent(source.source_id) + "/suggest")}>Find replacement</button>}
        </td></tr>}</Fragment>
      })}</tbody></table></>
}
