import { useEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import BriefLanguage, { storyWording, useBriefLanguage, type Language } from "./BriefLanguage"
import BriefAudio from "./BriefAudio"
import BriefEmail from "./BriefEmail"
import StoryView from "./StoryView"
import { deskUrl, getCurrentBrief, pinnedTimeline, presenter, type Brief, type ReadableDesk } from "./lib/brief"
import PresenterControls from "./PresenterControls"
import DeskSetup from "./DeskSetup"
import Corrections from "./Corrections"
import SourceHealthPanel from "./SourceHealthPanel"
import { Chip, ClaimCount, EditionRibbon, StoryLabel } from "./BriefChips"
import SegmentedControl from "./SegmentedControl"
import { roles as roleNames, statuses } from "./lib/display"
import { sourceAgreement } from "./lib/agreement"
import "./index.css"

const setupEnabled = import.meta.env.VITE_ENABLE_DESK_SETUP !== "false"
const requestedDesk = new URLSearchParams(location.search).get("desk")
const sampleDesk = "sample-data-centres"

type Story = Brief["stories"][number]
const roles = ["executive", "finance", "sales"] as const
type Role = typeof roles[number]
const dateFormat = new Intl.DateTimeFormat("en-MY", {
  day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Kuala_Lumpur",
})

function StoryCard({ deskId, story, role, eventCount, language }: { deskId: string, story: Story, role: Role, eventCount: number, language: Language }) {
  const wording = storyWording[language]
  const agreement = sourceAgreement(story.articles, story.claims)
  const storyUrl = `${deskUrl(deskId)}&story=${encodeURIComponent(story.id)}` + (language === "en" ? "" : "&language=" + language)
  return <article className="story">
    <div className="story-meta">
      <StoryLabel story={story} language={language} />
      <span>{story.updated_since ? "Updated since " + dateFormat.format(new Date(story.updated_since)) : "New"}</span>
    </div>
    <div>
      <h2 lang={language}><a className="story-link" href={storyUrl}>{story.headline.text}</a></h2>
      {story.summary.map((line, i) => {
        const claims = story.claims.filter(claim => line.claim_ids.includes(claim.id))
        const cited = new Set(claims.flatMap(claim => claim.evidence.filter(check => check.status === "pending" ||
          (check.verdict === "supported" && check.quote_check_passed && check.number_check_passed)).map(check => check.article_id)))
        return <p key={i} className="summary" lang={language}>{line.text}{" "}
          <span className="citations">{story.articles.map((article, n) => cited.has(article.id) &&
            <a key={article.id} href={article.url} aria-label={`Source ${n + 1}, ${article.outlet}`} data-outlet={article.outlet}>{n + 1}</a>)}</span>
        </p>
      })}
      <div className="interpretation" lang={language}><strong>{wording.why} · {roleNames[role]}</strong> <Chip>{wording.analysis}</Chip>
        <div className="role-copy">{roles.map(item =>
          <p key={item} aria-hidden={item !== role}>{story.why_it_matters[item]}</p>)}</div>
      </div>
      <p className="story-agreement"><a href={storyUrl + "#source-agreement"}>{agreement.label}</a>
        {agreement.partial && <span> · Partial coverage</span>}</p>
      <div className="evidence-links"><span lang={language}><ClaimCount story={story} language={language} /></span>
        <a href={storyUrl}>Evidence →</a>
        {eventCount > 0 && <a className="timeline-link" href={storyUrl + "#timeline"}>
          Timeline ({eventCount} {eventCount === 1 ? "event" : "events"})
        </a>}
      </div>
    </div>
  </article>
}

function RunCost({ metrics }: { metrics: NonNullable<Brief["run_metrics"]> }) {
  const cost = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD",
    minimumFractionDigits: 2, maximumFractionDigits: 4 }).format(metrics.estimated_usd)
  return <details className="run-cost">
    <summary>{metrics.completed ? "Run" : "Interrupted run"} · {metrics.elapsed_seconds.toLocaleString("en", { maximumFractionDigits: 1 })} s
      {" · "}{metrics.partial ? "Partial API cost estimate" : "Estimated API cost"} {cost} USD</summary>
    <p>{metrics.input_tokens.toLocaleString()} input tokens ({metrics.cached_input_tokens.toLocaleString()} cached)
      {" · "}{metrics.output_tokens.toLocaleString()} output tokens
      {" · "}{metrics.web_search_calls} web {metrics.web_search_calls === 1 ? "search" : "searches"}
      {" · "}{metrics.audio_seconds.toLocaleString("en", { maximumFractionDigits: 1 })} s of new speech</p>
    <p>Uses standard token rates, observed search calls and generated speech duration.
      {metrics.partial && " Some requests returned incomplete usage."}</p>
  </details>
}

function Edition({ brief: original, desks, onBriefChange }: { brief: Brief, desks: ReadableDesk[], onBriefChange: (brief: Brief) => void }) {
  const translation = useBriefLanguage(original)
  const brief = translation.edition ?? original
  const language = translation.edition ? translation.language : "en"
  const healthPanel = useRef<HTMLDetailsElement>(null)
  const [sectionsOpen, setSectionsOpen] = useState(false)
  const [healthOpen, setHealthOpen] = useState(false)
  const [refreshFailed, setRefreshFailed] = useState(false)
  const revision = useRef(0)
  function applyDemo(next: Brief) {
    revision.current++
    onBriefChange(next)
  }
  function openHealthPanel() {
    const panel = healthPanel.current
    if (!panel) return
    panel.open = true
    panel.querySelector("summary")?.focus({ preventScroll: true })
    panel.scrollIntoView()
  }
  useEffect(() => {
    function followFragment() {
      const fragment = location.hash
      if (fragment === "#source-health") {
        openHealthPanel()
      } else if (["#stories", "#corrections", "#talking-points", "#left-out"].includes(fragment)) {
        // The fragment target first exists after the stored brief loads.
        const section = document.getElementById(fragment.slice(1))
        section?.focus({ preventScroll: true })
        section?.scrollIntoView()
      }
    }
    followFragment()
    window.addEventListener("hashchange", followFragment)
    return () => window.removeEventListener("hashchange", followFragment)
  }, [])
  useEffect(() => {
    if (!healthOpen && !presenter) return
    const controller = new AbortController()
    let timer: number
    async function refresh() {
      try {
        if (!document.hidden) {
          const version = revision.current
          const nextBrief = await getCurrentBrief(brief.desk_id, controller.signal)
          if (controller.signal.aborted || version !== revision.current) return
          onBriefChange(nextBrief)
          setRefreshFailed(false)
        }
      } catch {
        if (!controller.signal.aborted) setRefreshFailed(true)
      } finally {
        if (!controller.signal.aborted) timer = window.setTimeout(refresh, 5000)
      }
    }
    void refresh()
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [healthOpen, onBriefChange, brief.desk_id])
  const firstStory = brief.stories[0]
  const readerRoles = roles.filter(role => !firstStory || firstStory.why_it_matters[role])
  const [role, setRole] = useState<Role>(readerRoles[0] ?? "executive")
  const funnel = brief.funnel
  const healthSummary = (Object.keys(statuses) as Array<keyof typeof statuses>).flatMap(status => {
    const count = brief.source_health.filter(source => source.status === status).length
    return count ? [count + " " + statuses[status]] : []
  }).join(" · ")
  const sample = /\s*\(sample\)$/i
  return <>
    <header>
      <div className="mast"><b>KopiDesk</b><span>Daily brief</span>
        {desks.length > 1 && <label className="desk-switch">Desk <select value={brief.desk_id}
          onChange={event => location.assign(deskUrl(event.target.value, true))}>
          {desks.map(desk => <option key={desk.id} value={desk.id}>{desk.name}</option>)}
        </select></label>}
        {setupEnabled && <a href="/setup">Desk setup</a>}</div>
      <EditionRibbon kind={brief.kind} />
      {presenter && <PresenterControls brief={original} onChange={applyDemo} />}
      <div className="desk-name"><h1>{brief.desk_name.replace(sample, "")}</h1>
        {sample.test(brief.desk_name) && <Chip>Sample data</Chip>}</div>
      <div className="tools">
        <div className="dateline"><time dateTime={brief.run_at}>{dateFormat.format(new Date(brief.run_at))}</time>
          <span>{brief.stories.length} {brief.stories.length === 1 ? "story" : "stories"}</span></div>
        <SegmentedControl label="Reader role" slide options={readerRoles.map(id => ({ id, name: roleNames[id] }))}
          selected={role} onSelect={setRole} />
      </div>
      <BriefEmail key={[brief.desk_id, brief.kind, brief.id, language].join("/")} brief={brief} language={language} />
      {original.kind === "normal" && <BriefLanguage state={translation} />}
      <BriefAudio key={language} recordings={brief.audio} translated={language !== "en"} />
    </header>
    <nav className="brief-sections" aria-label="In this brief">
      <button className="section-toggle" aria-expanded={sectionsOpen} aria-controls="section-links"
        onClick={() => setSectionsOpen(!sectionsOpen)}>In this brief <span aria-hidden="true">{sectionsOpen ? "▴" : "▾"}</span></button>
      <div id="section-links" className={sectionsOpen ? "expanded" : ""} onClick={event => {
        const link = (event.target as HTMLElement).closest("a")
        if (!link) return
        setSectionsOpen(false)
        if (link.hash === "#source-health") openHealthPanel()
        else document.getElementById(link.hash.slice(1))?.focus({ preventScroll: true })
      }}>
      <a href="#stories">Stories ({brief.stories.length})</a>
      <a href="#corrections">Corrected before publishing ({brief.corrections.length})</a>
      <a href="#talking-points">Talking points ({brief.talking_points.length})</a>
      <a href="#left-out">Left out today ({brief.left_out.length})</a>
      <a href="#source-health">Source health{healthSummary && " · " + healthSummary}</a>
      </div>
    </nav>
    <div className="funnel"><p>Read <b>{funnel.articles} articles</b> from {funnel.sources} sources in {funnel.languages} languages
      {" → "}<b>{funnel.grouped_stories} stories</b>{" → "}<b>{funnel.published_stories} in the brief</b></p>
      <div className="funnel-bars" aria-hidden="true">{[funnel.articles, funnel.grouped_stories, funnel.published_stories].map((value, i) =>
        <i key={i} style={{ width: Math.min(100, 100 * value / Math.max(1, funnel.articles)) + "%" }} />)}</div>
    </div>
    <section id="stories" tabIndex={-1} aria-label="Stories">
      {brief.quiet_day && <section className="end"><h2>Quiet day</h2><p>Few stories met the desk’s threshold today.</p></section>}
      {!brief.quiet_day && !brief.stories.length && <p>No stories in today’s brief.</p>}
      {brief.stories.map(story => <StoryCard key={story.id} deskId={brief.desk_id} story={story} role={role} language={language}
        eventCount={pinnedTimeline(brief, story).length} />)}
    </section>
    <Corrections brief={brief} />
    <section className="end" id="talking-points" tabIndex={-1} aria-labelledby="talking-title"><h2 id="talking-title">Talking points <Chip>Analysis</Chip></h2>
      {brief.talking_points.length ? <ul>{brief.talking_points.map((point, i) => <li key={i}>{point}</li>)}</ul> : <p>No talking points today.</p>}
    </section>
    <section className="end" id="left-out" tabIndex={-1} aria-labelledby="left-out-title"><h2 id="left-out-title">Left out today</h2>
      {brief.left_out.length ? <ul>{brief.left_out.map((item, i) => <li key={i}><strong>{item.title}</strong><p>{item.reason}</p></li>)}</ul> : <p>No stories left out.</p>}
    </section>
    <footer><strong>Coverage</strong><div><p>{brief.coverage_footer}</p>
      {original.run_metrics && <RunCost metrics={original.run_metrics} />}</div></footer>
    <details id="source-health" ref={healthPanel} onToggle={event => setHealthOpen(event.currentTarget.open)}>
      <summary>Source health{healthSummary && " · " + healthSummary}</summary>
      {refreshFailed && <p role="status">Refresh failed. Showing the last loaded brief. Retrying shortly.</p>}
      <SourceHealthPanel key={brief.kind + brief.id} brief={original} open={healthOpen} />
    </details>
  </>
}

function BriefPage() {
  const [desks, setDesks] = useState<ReadableDesk[] | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    async function loadDesks() {
      const r = await fetch("/desks", { signal: controller.signal })
      if (!r.ok) throw new Error()
      setDesks(await r.json() as ReadableDesk[])
    }
    loadDesks().catch(() => { if (!controller.signal.aborted) setDesks([]) })
    return () => controller.abort()
  }, [])
  const deskId = requestedDesk || (desks && (desks[0]?.id || sampleDesk))
  const [brief, setBrief] = useState<Brief | null>(null)
  const [error, setError] = useState("")
  useEffect(() => {
    if (!deskId) return
    const controller = new AbortController()
    getCurrentBrief(deskId, controller.signal).then(setBrief).catch((cause: Error) => {
      if (!controller.signal.aborted) setError(cause.message)
    })
    return () => controller.abort()
  }, [deskId])
  return <main>{brief ? <Edition desks={desks ?? []} brief={brief} onBriefChange={setBrief} /> : <>{setupEnabled && <a href="/setup">Desk setup</a>}<h1>Daily brief</h1>
    {error ? <p role="alert">{error}</p> : <p role="status">Loading the stored brief…</p>}</>}</main>
}

function App() {
  if (setupEnabled && location.pathname.replace(/\/$/, "") === "/setup") return <DeskSetup />
  const storyId = new URLSearchParams(location.search).get("story")
  if (location.pathname === "/" && storyId) return <StoryView deskId={requestedDesk || sampleDesk} storyId={storyId} />
  return <BriefPage />
}

createRoot(document.getElementById("root")!).render(<App />)
