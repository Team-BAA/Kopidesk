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

export default function SourceHealthPanel({ sources }: { sources: Brief["source_health"] }) {
  if (!sources.length) return <p>No source health was recorded for this brief.</p>
  return <ul className="health-sources">{sources.map(source =>
    <li key={source.source_id}>
      <div>
        <h3>{source.outlet}</h3>
        <span className={source.status === "ok" ? "health-ok" : "health-warning"}>{statusLabels[source.status]}</span>
      </div>
      <div>
        <dl className="health-fetch">
          <div><dt>Last fetch</dt><dd>{source.last_fetch
            ? <time dateTime={source.last_fetch}>{fetchTime.format(new Date(source.last_fetch))} MYT</time>
            : "No fetch recorded"}</dd></div>
          <div><dt>Fallback</dt><dd>{source.fallback?.replaceAll("_", " ") ?? "None recorded"}</dd></div>
        </dl>
        {source.reason && <p className="health-reason">{source.reason}</p>}
        <dl className="health-counts" aria-label="Source track record">{measures.map(([key, label]) =>
          <div key={key}><dt>{label}</dt><dd>{source.track_record[key]}</dd></div>
        )}</dl>
      </div>
    </li>
  )}</ul>
}
