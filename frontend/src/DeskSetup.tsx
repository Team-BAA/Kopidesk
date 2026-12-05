import { Fragment, useEffect, useState, type FormEvent } from "react"
import { ScorePill } from "./BriefChips"
import { languages, roles, sourceTypes } from "./lib/display"
import type { components } from "./lib/api"

type Draft = components["schemas"]["DraftDesk"]
type Desk = components["schemas"]["Desk"]
type DeskRequest = components["schemas"]["DeskRequest"]
type Stage = "idle" | "loading" | "researching" | "vetting" | "approving"

async function readResponse<T>(response: Response, missing?: string): Promise<T> {
  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    if (response.status === 404 && missing) throw new Error(missing)
    throw new Error(typeof error.detail === "string" ? error.detail : "The request failed. Please retry.")
  }
  return response.json()
}

async function read<T>(url: string, options?: RequestInit, missing?: string): Promise<T> {
  return readResponse<T>(await fetch(url, options), missing)
}

function post(body?: unknown): RequestInit {
  return body === undefined ? { method: "POST" } : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  }
}

const draftPath = (id: string) => "/desks/drafts/" + encodeURIComponent(id)
const approvedPath = (id: string) => "/desks/" + encodeURIComponent(id) + "/approved"
const message = (error: unknown) => error instanceof Error ? error.message : "Please retry."

function DeskForm({ start, busy }: { start: (input: DeskRequest) => void, busy: boolean }) {
  const [error, setError] = useState("")
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const field = (name: string) => String(form.get(name) ?? "").trim()
    const input: DeskRequest = {
      industry: field("industry"), company_lens: field("lens"),
      regions: field("regions").split(",").map(r => r.trim()).filter(Boolean),
      languages: (Object.keys(languages) as DeskRequest["languages"]).filter(key => form.has(key)),
      roles: (Object.keys(roles) as DeskRequest["roles"]).filter(key => form.has(key)),
    }
    if (!input.industry || !input.company_lens || !input.regions.length || !input.languages.length || !input.roles.length) {
      setError("Enter an industry, company lens and region, and select at least one language and reader role.")
      return
    }
    setError("")
    start(input)
  }

  return <form className="setup-form" onSubmit={submit}>
    <label>Industry<input name="industry" required placeholder="e.g. Data centres" /></label>
    <label>Company lens<input name="lens" required placeholder="e.g. Operator planning its next site" /></label>
    <label>Regions (comma-separated)<input name="regions" required placeholder="e.g. Malaysia, Australia" /></label>
    <fieldset><legend>Languages</legend>{Object.entries(languages).map(([value, label]) =>
      <label key={value}><input type="checkbox" name={value} defaultChecked={value === "en"} />{label}</label>)}</fieldset>
    <fieldset><legend>Reader roles</legend>{Object.entries(roles).map(([value, label]) =>
      <label key={value}><input type="checkbox" name={value} defaultChecked={value === "executive"} />{label}</label>)}</fieldset>
    {error && <p role="alert">{error}</p>}
    <button className="primary" disabled={busy}>Build desk</button>
  </form>
}

function Scorecard({ draft, selected, onSelect }: {
  draft: Draft, selected: number[], onSelect?: (indices: number[]) => void
}) {
  const rows = new Map(draft.scorecard?.map(row => [row.source_index, row]))
  return <section className="scorecard">
    <h2>Source scorecard</h2>
    <p>{draft.request.industry} · {draft.request.regions.join(", ")}</p>
    <table className="records score-table"><thead><tr>{["Source", "Decision", "Reachable", "Fresh", "Relevance", "Type"].map(name =>
      <th scope="col" key={name}>{name}</th>)}</tr></thead>
      <tbody>{draft.proposal.sources.map((source, index) => {
        const row = rows.get(index)
        return <Fragment key={index}><tr><th scope="row"><a href={source.site}>{source.name}</a>
          <small>{languages[source.language]}</small></th>
          <td data-label="Decision"><ScorePill verdict={row?.verdict} /></td>
          <td data-label="Reachable">{row ? row.reachable ? "Yes" : "No" : "Pending"}</td>
          <td data-label="Fresh">{row?.fresh == null ? "Unknown" : row.fresh ? "Yes" : "No"}</td>
          <td data-label="Relevance">{row?.relevance == null ? "Unassessed" : row.relevance + "/10"}</td>
          <td data-label="Type">{sourceTypes[row?.source_type ?? source.type]}</td>
        </tr>{row && <tr className="detail-row"><td colSpan={6}><p>{row.reason}</p>
          {onSelect && row.verdict === "accept" && row.reachable && source.feed_address && <div className="js-option">
            <label><input type="checkbox" checked={selected.includes(index)}
              onChange={event => onSelect(event.target.checked ? [...selected, index] : selected.filter(item => item !== index))} />
              Render JavaScript for {source.name}</label>
            <small>Loads pages that need JavaScript to display their articles.</small></div>}
        </td></tr>}</Fragment>
      })}</tbody></table>
  </section>
}

function Approved({ desk }: { desk: Desk }) {
  return <section className="saved-desk">
    <h2>Approved desk</h2><p><strong>{desk.name}</strong> · {desk.sources.length} approved {desk.sources.length === 1 ? "source" : "sources"}</p>
    <p>{desk.company_lens} · {desk.regions.join(", ")}</p>
    <ul>{desk.sources.map(source => <li key={source.id}><a href={source.url}>{source.name}</a></li>)}</ul>
    <CollectNews key={desk.id} deskId={desk.id} />
  </section>
}

function CollectNews({ deskId }: { deskId: string }) {
  type Status = components["schemas"]["CollectionStatus"]
  const path = "/desks/" + encodeURIComponent(deskId) + "/collection"
  const [status, setStatus] = useState<Status | null>(null)
  const [disconnected, setDisconnected] = useState(false)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState("")
  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const result = await read<Status>(path, { signal: controller.signal })
        if (controller.signal.aborted) return
        setStatus(result)
        setDisconnected(false)
        if (result.state !== "running") return
      } catch {
        if (controller.signal.aborted) return
        setDisconnected(true)
      }
      timer = setTimeout(poll, 2000)
    }
    void poll()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [path, refresh])

  async function start() {
    setStarting(true)
    setError("")
    try {
      setStatus(await read<Status>(path, post({ lookback_days: 7 })))
    } catch (cause) {
      setError(message(cause))
    } finally {
      setStarting(false)
      setRefresh(value => value + 1)
    }
  }

  return <>
    <div className="setup-actions">
      <button className="primary" onClick={start} disabled={!status || disconnected || starting || status.state === "running"}>
        Collect news
      </button>
      {status?.brief_id && <a href={"/?" + new URLSearchParams({ desk: deskId, brief: status.brief_id })}>Open brief</a>}
    </div>
    <p role="status">{starting ? "Starting collection…" : status?.message}</p>
    {disconnected && <p role="status">Could not read collection status. Reconnecting…</p>}
    {error && <p role="alert">{error}</p>}
  </>
}

export default function DeskSetup() {
  const [initialId] = useState(() => new URLSearchParams(location.search).get("draft"))
  const [draft, setDraft] = useState<Draft | null>(null)
  const [javascriptSources, setJavascriptSources] = useState<number[]>([])
  const [approved, setApproved] = useState<Desk | null>(null)
  const [approvalNotice, setApprovalNotice] = useState("")
  const [backup, setBackup] = useState<Desk | null>(null)
  const [loadingBackup, setLoadingBackup] = useState(false)
  const [backupError, setBackupError] = useState("")
  const [stage, setStage] = useState<Stage>(initialId ? "loading" : "idle")
  const [error, setError] = useState("")
  const id = draft?.id

  useEffect(() => {
    document.title = "Desk setup | KopiDesk"
    if (!initialId) return
    const controller = new AbortController()
    const options = { signal: controller.signal }
    async function restore(id: string) {
      const saved = await read<Draft>(draftPath(id), options)
      setDraft(saved)
      const result = await fetch(approvedPath(id), options)
      if (result.ok) setApproved(await result.json())
      else if (result.status !== 404) throw new Error("Could not verify this desk’s approval. Reload to retry.")
    }
    restore(initialId).catch(cause => {
      if (!controller.signal.aborted) setError(message(cause))
    }).finally(() => { if (!controller.signal.aborted) setStage("idle") })
    return () => controller.abort()
  }, [initialId])

  useEffect(() => {
    if (stage !== "vetting" || !id) return
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    async function poll(path: string) {
      try {
        const saved = await read<Draft>(path, { signal: controller.signal })
        if (!controller.signal.aborted) setDraft(current =>
          current?.id === saved.id && (current.scorecard?.length ?? 0) < (saved.scorecard?.length ?? 0) ? saved : current)
      } catch { /* The vet request reports failures. A missed progress read can retry. */ }
      if (!controller.signal.aborted) timer = setTimeout(() => poll(path), 1200)
    }
    const path = draftPath(id)
    timer = setTimeout(() => poll(path), 1000)
    return () => { controller.abort(); clearTimeout(timer) }
  }, [id, stage])

  async function vet(id: string) {
    setError("")
    setStage("vetting")
    try { setDraft(await read<Draft>(draftPath(id) + "/vet", post())) }
    catch (cause) { setError(message(cause)) }
    finally { setStage("idle") }
  }

  async function start(input: DeskRequest) {
    setBackupError("")
    setError("")
    setStage("researching")
    try {
      const result = await read<Draft>("/desks/drafts", post(input))
      setDraft(result)
      history.replaceState(null, "", "?draft=" + encodeURIComponent(result.id))
      await vet(result.id)
    } catch (cause) { setError(message(cause)); setStage("idle") }
  }

  async function approve() {
    if (!id) return
    setError("")
    setStage("approving")
    try {
      const response = await fetch(draftPath(id) + "/approve", post({javascript_source_indices: javascriptSources}))
      if (response.status === 409) {
        const saved = await fetch(approvedPath(id))
        if (saved.ok) {
          setApproved(await readResponse<Desk>(saved))
          setApprovalNotice("This desk was already approved. Its saved configuration is shown below.")
          return
        }
      }
      setApproved(await readResponse<Desk>(response))
    }
    catch (cause) { setError(message(cause)) }
    finally { setStage("idle") }
  }

  async function useBackup() {
    setLoadingBackup(true)
    setBackupError("")
    try {
      setBackup(await read<Desk>("/desks/demo-backup", {}, "No demo backup has been saved yet."))
    } catch (cause) { setBackupError(message(cause)) }
    finally { setLoadingBackup(false) }
  }

  const checked = draft?.scorecard?.length ?? 0
  const complete = draft && checked === draft.proposal.sources.length
  const hasFeed = draft?.scorecard?.some(row => row.verdict === "accept" && row.reachable && draft.proposal.sources[row.source_index]?.feed_address)
  const step = approved || backup || complete || stage === "approving" ? 2 : draft || stage === "vetting" ? 1 : 0
  return <main className="setup">
    <div className="mast"><b>KopiDesk</b><a href="/">Daily brief</a></div>
    <h1>Desk setup</h1>
    <div className="setup-layout">
    <ol className="setup-steps" aria-label="Desk setup stages">{["Researching", "Vetting", "Approving"].map((name, index) =>
      <li key={name} aria-current={step === index ? "step" : undefined}>{name}</li>)}</ol>
    <div>{backup ? <>
      <Approved desk={backup} />
      <div className="setup-actions"><a href={"?draft=" + encodeURIComponent(backup.id)}>View stored scorecard</a>
        <button onClick={() => setBackup(null)}>Back to setup</button></div>
    </> : <>
      {!draft && stage !== "loading" && <DeskForm busy={stage !== "idle"} start={start} />}
      <p role="status">{stage === "loading" ? "Loading stored scorecard…" :
        stage === "researching" ? "Finding candidate sources…" :
        stage === "approving" ? "Saving approval…" :
        draft ? checked + " of " + draft.proposal.sources.length + " sources checked." : ""}</p>
      {draft && <progress aria-label="Sources checked" value={checked} max={draft.proposal.sources.length || 1} />}
      {error && <p role="alert">{error}</p>}
      {approvalNotice && <p role="status">{approvalNotice}</p>}
      {approved && <Approved desk={approved} />}
      {draft && <><Scorecard draft={draft} selected={javascriptSources}
          onSelect={!approved && complete && stage === "idle" ? setJavascriptSources : undefined} />
        {!approved && (complete ? <>
          <button className="primary" onClick={approve} disabled={stage !== "idle" || !hasFeed}>Approve desk</button>
          {!hasFeed && <p>No reachable feeds were accepted for this desk.</p>}
        </> : <button onClick={() => vet(draft.id)} disabled={stage !== "idle"}>
          {stage === "vetting" ? "Checking sources…" : "Resume source checks"}</button>)}
      </>}
      <div className="setup-actions"><button className="text-button" onClick={useBackup} disabled={loadingBackup}>
        {loadingBackup ? "Loading stored desk…" : "Use stored demo desk"}</button>
        {(draft || initialId) && <a href="/setup">Start a new desk</a>}</div>
      {backupError && <p role="alert">{backupError}</p>}
    </>}</div></div>
  </main>
}
