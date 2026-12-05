import { useEffect, useRef, useState } from "react"
import type { components } from "./lib/api"
import type { Brief } from "./lib/brief"

const statusLabels = { ok: "OK", degraded: "Degraded", down: "Down" }
const fetchTime = new Intl.DateTimeFormat("en-MY", {
  day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  timeZone: "Asia/Kuala_Lumpur",
})
const measures = [
  ["fetched", "Fetched"], ["kept", "Kept"], ["passed_checking", "Passed checking"],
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
    <p>{score.verdict === "accept" ? "Accept" : "Reject"} · {score.source_type} · {candidate.language}</p>
    <dl className="health-counts">
      <div><dt>Reachable</dt><dd>{score.reachable ? "Yes" : "No"}</dd></div>
      <div><dt>Fresh</dt><dd>{score.fresh == null ? "Unknown" : score.fresh ? "Yes" : "No"}</dd></div>
      <div><dt>Relevance</dt><dd>{score.relevance == null ? "Unassessed" : score.relevance + "/10"}</dd></div>
      <div><dt>Posts sampled</dt><dd>{score.sample_size}</dd></div>
    </dl>
    <p>{score.reason}</p>
    <button disabled={busy || !canApprove} onClick={() => decide("approve")}>Approve</button>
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
    {brief.kind === "outage_test" && review && <button disabled={busy} onClick={() => act("", true)}>Reset outage demo</button>}
    <ul className="health-sources">{sources.map(source => {
      const card = review?.cards.find(c => c.original.id === source.source_id)
      return <li key={source.source_id}>
        <div>
          <h3>{source.outlet}</h3>
          <span className={source.status === "ok" ? "health-ok" : "health-warning"}>{statusLabels[source.status]}</span>
        </div>
        <div>
          <dl className="health-fetch">
            <div><dt>Last fetch</dt><dd>{source.last_fetch
              ? <time dateTime={source.last_fetch}>{fetchTime.format(new Date(source.last_fetch))} MYT</time>
              : "No fetch recorded"}</dd></div>
            {source.extractor && <div><dt>Article extractor</dt>
              <dd>{source.extractor === "crawl4ai" ? "Crawl4AI" : "trafilatura"}</dd></div>}
            <div><dt>Fallback</dt><dd>{source.fallback?.replaceAll("_", " ") ?? "None recorded"}</dd></div>
          </dl>
          {source.reason && <p className="health-reason">{source.reason}</p>}
          <dl className="health-counts" aria-label="Source track record">{measures.map(([key, label]) =>
            <div key={key}><dt>{label}</dt><dd>{source.track_record[key]}</dd></div>
          )}</dl>
          {card ? <ReplacementCard card={card} busy={busy} decide={choice => act(card.id + "/" + choice)} />
            : review?.eligible.includes(source.source_id) && <button disabled={busy}
                onClick={() => act(encodeURIComponent(source.source_id) + "/suggest")}>Find replacement</button>}
        </div>
      </li>
    })}</ul></>
}
