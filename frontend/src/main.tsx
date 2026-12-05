import { useEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import BriefLanguage, { storyWording, useBriefLanguage, type Language } from "./BriefLanguage"
import BriefAudio from "./BriefAudio"
import StoryView from "./StoryView"
import { deskUrl, getCurrentBrief, pinnedTimeline, type Brief, type ReadableDesk } from "./lib/brief"
import DeskSetup from "./DeskSetup"
import Corrections from "./Corrections"
import SourceHealthPanel from "./SourceHealthPanel"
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
const titleCase = (value: string) => value.charAt(0).toUpperCase() + value.slice(1)

function StoryCard({ deskId, story, role, eventCount, language }: { deskId: string, story: Story, role: Role, eventCount: number, language: Language }) {
  const wording = storyWording[language]
  const storyUrl = `${deskUrl(deskId)}&story=${encodeURIComponent(story.id)}` + (language === "en" ? "" : "&language=" + language)
  return <article className="story">
    <div className="story-meta">
      <strong className={story.label === "unconfirmed" ? "warning" : ""}>{wording[story.label]}</strong>
      <span>{story.updated_since ? "Updated since " + dateFormat.format(new Date(story.updated_since)) : "New"}</span>
    </div>
    <div>
      <h2 lang={language}><a className="story-link" href={storyUrl}>{story.headline.text}</a></h2>
      {story.summary.map((line, i) => {
        const claims = story.claims.filter(claim => line.claim_ids.includes(claim.id))
        const cited = new Set(claims.flatMap(claim => claim.evidence.map(check => check.article_id)))
        return <p key={i} className="summary" lang={language}>{line.text}{" "}
          {story.articles.map((article, n) => cited.has(article.id) &&
            <sup key={article.id}><a href={article.url} aria-label={`Source ${n + 1}, ${article.outlet}`} title={article.outlet}>[{n + 1}]</a></sup>)}
        </p>
      })}
      <div className="interpretation" lang={language}><strong>{wording.why}</strong> <small>{wording.analysis}</small>
        <p>{story.why_it_matters[role]}</p>
      </div>
      <p className="count" lang={language}>{wording.checked(story.checked_claim_count, story.claims.length)}</p>
      {eventCount > 0 && <a className="timeline-link" href={storyUrl + "#timeline"}>
        Timeline ({eventCount} {eventCount === 1 ? "event" : "events"})
      </a>}
    </div>
  </article>
}

function Edition({ brief: original, desks, onBriefChange }: { brief: Brief, desks: ReadableDesk[], onBriefChange: (brief: Brief) => void }) {
  const translation = useBriefLanguage(original)
  const brief = translation.edition ?? original
  const language = translation.edition ? translation.language : "en"
  const healthPanel = useRef<HTMLDetailsElement>(null)
  const [healthOpen, setHealthOpen] = useState(false)
  const [refreshFailed, setRefreshFailed] = useState(false)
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
      } else if (["#corrections", "#talking-points", "#left-out"].includes(fragment)) {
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
    if (!healthOpen) return
    const controller = new AbortController()
    let timer: number
    async function refresh() {
      try {
        if (!document.hidden) {
          const nextBrief = await getCurrentBrief(brief.desk_id, controller.signal)
          if (controller.signal.aborted) return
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
  return <>
    <header>
      <div className="mast"><b>KopiDesk</b><span>Daily brief</span>
        {desks.length > 1 && <label className="desk-switch">Desk <select value={brief.desk_id}
          onChange={event => location.assign(deskUrl(event.target.value, true))}>
          {desks.map(desk => <option key={desk.id} value={desk.id}>{desk.name}</option>)}
        </select></label>}
        {setupEnabled && <a href="/setup">Desk setup</a>}</div>
      <h1>{brief.desk_name}</h1>
      <div className="tools">
        <div className="dateline"><time dateTime={brief.run_at}>{dateFormat.format(new Date(brief.run_at))}</time>
          <span>{brief.stories.length} {brief.stories.length === 1 ? "story" : "stories"}</span></div>
        <fieldset><legend>Reader role</legend>{readerRoles.map(item =>
          <label key={item}><input type="radio" name="role" checked={role === item} onChange={() => setRole(item)} /><span>{titleCase(item)}</span></label>)}</fieldset>
      </div>
      {original.kind === "normal" && <BriefLanguage state={translation} />}
      {translation.edition ? brief.audio.anchor && <audio key={brief.audio.anchor.file}
        controls preload="metadata" src={brief.audio.anchor.file} aria-label="Translated news anchor" />
        : <BriefAudio recordings={original.audio} />}
    </header>
    <dl className="funnel" aria-label="Read-to-brief funnel">{Object.entries({
      "Articles read": funnel.articles, "Sources": funnel.sources, "Languages": funnel.languages,
      "Grouped stories": funnel.grouped_stories, "In the brief": funnel.published_stories,
    }).map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
    {brief.quiet_day && <section className="end"><h2>Quiet day</h2><p>Few stories met the desk’s threshold today.</p></section>}
    {!brief.quiet_day && !brief.stories.length && <p>No stories in today’s brief.</p>}
    {brief.stories.map(story => <StoryCard key={story.id} deskId={brief.desk_id} story={story} role={role} language={language}
      eventCount={pinnedTimeline(brief, story).length} />)}
    <nav aria-label="Brief sections"><a href="#corrections">Corrected before publishing ({brief.corrections.length})</a>
      <a href="#talking-points">Talking points</a><a href="#left-out">Left out today ({brief.left_out.length})</a>
      <a href="#source-health" onClick={openHealthPanel}>Source health</a></nav>
    <Corrections brief={brief} />
    <section className="end" id="talking-points" tabIndex={-1} aria-labelledby="talking-title"><h2 id="talking-title">Talking points <small>Analysis</small></h2>
      {brief.talking_points.length ? <ul>{brief.talking_points.map((point, i) => <li key={i}>{point}</li>)}</ul> : <p>No talking points today.</p>}
    </section>
    <section className="end" id="left-out" tabIndex={-1} aria-labelledby="left-out-title"><h2 id="left-out-title">Left out today</h2>
      {brief.left_out.length ? <ul>{brief.left_out.map((item, i) => <li key={i}><strong>{item.title}</strong><p>{item.reason}</p></li>)}</ul> : <p>No stories left out.</p>}
    </section>
    <footer><strong>Coverage</strong><p>{brief.coverage_footer}</p></footer>
    <details id="source-health" ref={healthPanel} onToggle={event => setHealthOpen(event.currentTarget.open)}>
      <summary>Source health ({brief.source_health.length})</summary>
      {refreshFailed && <p role="status">Refresh failed. Showing the last loaded brief. Retrying shortly.</p>}
      <SourceHealthPanel key={brief.kind + brief.id} brief={original} open={healthOpen} onBriefChange={onBriefChange} />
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
