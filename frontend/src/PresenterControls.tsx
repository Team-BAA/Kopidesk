import { useEffect, useRef, useState } from "react"
import type { components } from "./lib/api"
import type { Brief } from "./lib/brief"

type Outage = components["schemas"]["PreparedOutage"]
type Action = "outage" | "rerun" | "plant" | "reset"
const editions = { normal: "Normal brief", outage_test: "Simulated outage", planted_error_test: "Planted error" }

export default function PresenterControls({ brief, onChange }: { brief: Brief, onChange: (next: Brief) => void }) {
  const base = "/desks/" + encodeURIComponent(brief.desk_id)
  const [sources, setSources] = useState<Outage[]>([])
  const [lookup, setLookup] = useState<"loading" | "ready" | "failed">("loading")
  const [retry, setRetry] = useState(0)
  const [busy, setBusy] = useState<Action | null>(null)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const latestAction = useRef(0)

  useEffect(() => {
    const controller = new AbortController()
    setLookup("loading")
    async function load() {
      const res = await fetch(base + "/demo/outage-sources", { signal: controller.signal })
      if (!res.ok) throw new Error()
      const choices: Outage[] = await res.json()
      if (!controller.signal.aborted) { setSources(choices); setLookup("ready") }
    }
    load().catch(() => { if (!controller.signal.aborted) setLookup("failed") })
    return () => controller.abort()
  }, [base, brief.id, brief.kind, retry])

  async function act(action: Action, source?: Outage) {
    const version = ++latestAction.current
    setBusy(action)
    setError("")
    setNotice("")
    try {
      const path = source ? "/sources/" + encodeURIComponent(source.source_id) + "/" + action
        : action === "plant" ? "/plant-an-error" : "/reset"
      const res = await fetch(base + "/demo" + path, action === "plant"
        ? { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled: true }) }
        : { method: "POST" })
      if (!res.ok) {
        const problem = await res.json().catch(() => ({}))
        throw new Error(typeof problem.detail === "string" ? problem.detail : "The demo action failed.")
      }
      // A rerun returns one health row. Read the desk again to include concurrent presenter changes.
      const result = action === "rerun" ? await fetch(base + "/brief") : res
      if (!result.ok) throw new Error("The source reran, but its updated brief could not be loaded.")
      const next: Brief = await result.json()
      if (version !== latestAction.current) return
      onChange(next)
      if (action === "rerun" && next.id === brief.id) setNotice(source?.name + " rerun complete.")
    } catch (cause) {
      if (version === latestAction.current) setError(cause instanceof Error ? cause.message : "The demo action failed.")
    } finally {
      if (version === latestAction.current) setBusy(null)
    }
  }

  const normal = brief.kind === "normal"
  const active = sources.find(source => source.brief_id === brief.id)
  return <fieldset className="demo-controls"><legend>Demo controls</legend>
    <p aria-live="polite">Selected edition · {editions[brief.kind]}</p>
    <div className="presenter-actions">
      {normal && lookup === "ready" && sources.map(source =>
        <button key={source.source_id} disabled={!!busy} onClick={() => act("outage", source)}>Simulate {source.name} outage</button>)}
      {normal && <button disabled={!!busy} onClick={() => act("plant")}>Plant an error</button>}
      {brief.kind === "outage_test" && active && <button disabled={!!busy} onClick={() => act("rerun", active)}>Rerun {active.name}</button>}
      {(!normal || busy === "plant") && <button disabled={busy === "reset"} onClick={() => act("reset")}>Reset to normal brief</button>}
      {brief.kind === "planted_error_test" && <a href="#corrections">Inspect correction</a>}
    </div>
    {normal && lookup === "ready" && !sources.length && <p>No outage is prepared for this edition.</p>}
    {lookup === "failed" && <p role="alert">Could not load prepared outage sources. <button onClick={() => setRetry(n => n + 1)}>Retry</button></p>}
    {busy && <p role="status">{busy === "rerun" ? "Rerunning the selected source…" : "Updating the demo edition…"}</p>}
    {notice && brief.kind === "outage_test" && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
  </fieldset>
}
