import { useEffect, useRef, useState, type FormEvent } from "react"
import type { components } from "./lib/api"
import { deskUrl, editionUrl, getCurrentBrief, pinnedTimeline, type Brief } from "./lib/brief"
import { notices, requestedLanguage, translationPath, type Language } from "./BriefLanguage"
import QuoteTranslation from "./QuoteTranslation"
import { Chip, ClaimCount, EditionRibbon, StoryLabel } from "./BriefChips"
import { languages, readDepths, verdicts } from "./lib/display"
import "./story-view.css"

type Story = components["schemas"]["Story"]
type Article = components["schemas"]["Article"]
type Citation = Story["claims"][number]["evidence"][number]
type Answer = components["schemas"]["StoryAnswer"]
type Events = Brief["threads"][number]["events"]

function Agreement({ articles, checks }: { articles: Map<string, Article>, checks: Citation[][] }) {
  const agree = new Set<string>(), differ = new Set<string>()
  let incomplete = false
  for (const row of checks) {
    const reviewed = new Set<string>()
    for (const evidence of row) {
      const article = articles.get(evidence.article_id)
      if (!article || evidence.status === "pending") continue
      reviewed.add(article.id)
      if (evidence.verdict === "contradicted" && evidence.quote_check_passed) differ.add(article.source_id)
      if (evidence.verdict === "supported" && evidence.quote_check_passed && evidence.number_check_passed
          && article.read_depth === "full_text") agree.add(article.source_id)
    }
    if (reviewed.size < articles.size) incomplete = true
  }
  for (const source of differ) agree.delete(source)
  return <p className="agreement-count">
    <strong>{agree.size} {agree.size === 1 ? "source agrees" : "sources agree"}, {differ.size} {differ.size === 1 ? "differs" : "differ"}</strong>
    {incomplete && <span> · Partial source coverage in this edition</span>}
  </p>
}

function EvidenceVerdict({ check, article }: { check: Citation, article: Article }) {
  if (check.status === "pending") return <Chip tone="warn">Awaiting check</Chip>
  if (check.verdict !== "supported") return <Chip tone="bad">{verdicts[check.verdict]}</Chip>
  if (article.read_depth === "full_text" && check.quote_check_passed && check.number_check_passed) {
    return <Chip tone="ok" icon="✓">{verdicts.supported}</Chip>
  }
  return <Chip tone="warn">Unchecked</Chip>
}

function Passages({ sentences, language, glosses }: {
  sentences: Article["sentences"], language?: Article["language"], glosses?: Brief["quote_glosses"],
}) {
  return sentences.map(sentence => <figure key={sentence.number} className="source-passage">
    <figcaption>Sentence {sentence.number}</figcaption>
    <blockquote lang={language}>{sentence.text}</blockquote>
    <QuoteTranslation glosses={glosses} language={language} original={sentence.text} />
  </figure>)
}

function hasDisplayedPassages(answer: Answer, articles: Article[]) {
  return answer.sources.length > 0 && answer.sources.every(source => {
    const article = articles.find(item => item.id === source.article_id)
    return article?.url === source.url && source.sentences.length > 0 && source.sentences.every(cited =>
      article.sentences.some(stored => stored.number === cited.number && stored.text === cited.text))
  })
}

function Questions({ endpoint, articles }: { endpoint: string, articles: Article[] }) {
  const [question, setQuestion] = useState("")
  const [answer, setAnswer] = useState<Answer | null>(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState("")

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending || !question.trim()) return
    setPending(true)
    setError("")
    setAnswer(null)
    try {
      const response = await fetch(endpoint, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim() }),
      })
      if (response.status === 404) {
        setError("This story is no longer in the current brief. Return to the daily brief.")
        return
      }
      if (!response.ok) throw new Error()
      const reply: Answer = await response.json()
      // A new run or a demo reset can change the current brief after this page loads.
      if (reply.covered && !hasDisplayedPassages(reply, articles)) {
        setError("The answer cites a passage outside this version of the story. Refresh to load the current story.")
        return
      }
      setAnswer(reply)
    } catch {
      setError("The question could not be answered. Please try again.")
    } finally {
      setPending(false)
    }
  }

  return <section className="end">
    <h2><label htmlFor="story-question">Ask about this story</label></h2>
    <div>
      <form onSubmit={ask}>
        <div className="suggestions">{["What do the sources agree on?", "Which details remain uncertain?"].map(prompt =>
          <button type="button" key={prompt} disabled={pending} onClick={() => {
            setQuestion(prompt); setAnswer(null); setError(""); document.getElementById("story-question")?.focus()
          }}>{prompt}</button>)}</div>
        <textarea placeholder="Ask about this story’s sources" id="story-question" rows={2} value={question} required readOnly={pending}
          onChange={event => { setQuestion(event.target.value); setAnswer(null); setError("") }} />
        <button disabled={pending || !question.trim()}>Ask question</button>
      </form>
      <div aria-live="polite">
        {pending && <p>Reading the story’s sources…</p>}
        {error && <p role="alert">{error}</p>}
        {answer && <div className="question-answer">
          <h3>{answer.label}</h3><p>{answer.answer}</p>
          {answer.covered && answer.sources.map(source => <div className="claim-source" key={source.article_id}>
            <a href={source.url}>{source.outlet}</a>
            <Passages sentences={source.sentences} language={articles.find(a => a.id === source.article_id)?.language} />
          </div>)}
        </div>}
      </div>
    </div>
  </section>
}

const eventDate = new Intl.DateTimeFormat("en-MY", {
  day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
})

function Timeline({ events, headline }: { events: Events, headline: string }) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (location.hash === "#timeline") heading.current?.focus()
  }, [])

  const ordered = [...events].sort((a, b) => a.date.localeCompare(b.date))
  return <section className="end" aria-labelledby="timeline">
    <h2 id="timeline" tabIndex={-1} ref={heading}>Timeline</h2>
    <div>
      <p className="source-meta">These events have not been claim-checked.</p>
      <ol className="timeline-events">{ordered.map((event, index) => <li key={index}>
        <time dateTime={event.date}>{eventDate.format(new Date(event.date))}</time>
        <p>{event.text} <a href={event.source_url}>Source</a></p>
      </li>)}<li><strong>Today</strong><p>{headline}</p></li></ol>
    </div>
  </section>
}

function StoryEvidence({ story, events, endpoint, glosses, language, corrections }: {
  story: Story, events: Events, endpoint: string, glosses: Brief["quote_glosses"], language: Language, corrections: Brief["corrections"],
}) {
  const articles = new Map(story.articles.map(article => [article.id, article]))
  return <>
    <header>
      <h1 lang={language}>{story.headline.text}</h1>
      <p className="evidence-count" lang={language}><StoryLabel story={story} language={language} />
        <ClaimCount story={story} language={language} /></p>
    </header>
    <section className="end">
      <h2>Source agreement</h2>
      <div><Agreement articles={articles} checks={story.claims.map(claim => claim.evidence)} />
        <p className="source-meta">Each outlet counts once. Agreement requires full-text support for at least one published claim.
          A conflicting cited passage counts as a difference. Silence counts toward neither.</p>
        {corrections.filter(c => c.story_id === story.id && c.evidence.some(e => e.verdict === "contradicted")).map((c, i) =>
          <details key={i}><summary>Before correction · {c.before}</summary>
            <Agreement articles={articles} checks={[c.evidence]} />
            {c.evidence.filter(e => e.verdict === "contradicted").map(e => {
              const source = articles.get(e.article_id)
              return source && <div key={source.id}><a href={source.url}>{source.outlet}</a>
                <Passages sentences={source.sentences.filter(s => e.sentence_numbers.includes(s.number))}
                  language={source.language} glosses={glosses} /></div>
            })}
          </details>)}
      </div>
    </section>
    <section className="end">
      <h2>Claim evidence</h2>
      <div>{story.claims.map((claim, index) => <details key={claim.id} open={index === 0}>
        <summary>{claim.text}</summary>
        {claim.evidence.map(check => {
          const article = articles.get(check.article_id)
          if (!article) return <p key={check.article_id}>Source unavailable.</p>
          const sentences = check.status === "pending" ? [] : article.sentences.filter(sentence => check.sentence_numbers.includes(sentence.number))
          return <div className="claim-source" key={article.id}>
            <div className="evidence-byline"><a href={article.url}>{article.outlet}</a>
              <EvidenceVerdict check={check} article={article} /></div>
            <p className="source-meta">{languages[article.language]} · <Chip>{readDepths[article.read_depth]}</Chip></p>
            <Passages sentences={sentences} language={article.language} glosses={glosses} />
            {check.status !== "pending" && !sentences.length && <p>No sentence cited.</p>}
            {check.status !== "pending" && check.reason && <p className="evidence-reason">{check.reason}</p>}
          </div>
        })}
      </details>)}
      {!story.claims.length && <p>No claims recorded for this story.</p>}</div>
    </section>
    {story.disagreements.length > 0 && <section className="end">
      <h2>Where sources disagree</h2>
      <div>{story.disagreements.map((item, index) => <div className="disagreement" key={index}>
        <div className="disagreement-sources">{item.article_ids.map(id => {
          const article = articles.get(id)
          return article && <div key={id}><a href={article.url}>{article.outlet}</a>
            <p className="source-meta">{languages[article.language]} · {readDepths[article.read_depth]}</p></div>
        })}</div><p>{item.description}</p>
      </div>)}</div>
    </section>}
    <section className="end">
      <h2>Sources</h2>
      <ul className="story-sources">{story.articles.map(article => <li key={article.id}>
        <a href={article.url}>{article.outlet}</a>
        <span className="source-meta">{languages[article.language]} · {readDepths[article.read_depth]}</span>
      </li>)}</ul>
    </section>
    {events.length > 0 && <Timeline events={events} headline={story.headline.text} />}
    <Questions endpoint={editionUrl(endpoint + "/questions", true)} articles={story.articles} />
  </>
}

export default function StoryView({ deskId, storyId }: { deskId: string, storyId: string }) {
  const [brief, setBrief] = useState<Brief | null>(null)
  const [language, setLanguage] = useState<Language>("en")
  const [fallback, setFallback] = useState(false)
  const story = brief?.stories.find(item => item.id === storyId)
  const [error, setError] = useState("")
  const endpoint = `/desks/${encodeURIComponent(deskId)}/stories/${encodeURIComponent(storyId)}`
  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      try {
        const stored = await getCurrentBrief(deskId, controller.signal)
        const requested = requestedLanguage()
        if (requested !== "en" && stored.kind === "normal") {
          try {
            const response = await fetch(translationPath(stored, requested), { signal: controller.signal })
            if (!response.ok) throw new Error()
            const translated: Brief = await response.json()
            if (!controller.signal.aborted) { setBrief(translated); setLanguage(requested) }
            return
          } catch {
            if (controller.signal.aborted) return
            setFallback(true)
          }
        }
        setBrief(stored)
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "The stored brief could not be loaded.")
      }
    }
    void load()
    return () => controller.abort()
  }, [deskId])
  useEffect(() => {
    if (story) document.title = `${story.headline.text} | KopiDesk`
  }, [story])

  return <main className="story-view">
    <div className="mast"><b>KopiDesk</b><a href={deskUrl(deskId) + (language === "en" ? "" : "&language=" + language)}>Back to daily brief</a></div>
    {brief && <EditionRibbon kind={brief.kind} />}
    {language !== "en" && <p lang={language}>{notices[language]}</p>}
    {fallback && <p role="status">Translation unavailable. Showing the checked English original.</p>}
    {brief && story ? <StoryEvidence corrections={brief.corrections} story={story} language={language} glosses={brief.quote_glosses} events={pinnedTimeline(brief, story)} endpoint={endpoint} /> : <>
      <h1>Story evidence</h1>
      {brief || error ? <p role="alert">{error || "This story is absent from the current brief."}</p> : <p role="status">Loading the stored story…</p>}
    </>}
  </main>
}
