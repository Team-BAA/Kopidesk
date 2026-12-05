import { Fragment } from "react"
import { Chip } from "./BriefChips"
import { readDepths } from "./lib/display"
import type { Brief } from "./lib/brief"
import QuoteTranslation from "./QuoteTranslation"

type Story = Brief["stories"][number]
type Correction = Brief["corrections"][number]

// Walk the longest common subsequence so repeated words stay in reading order.
function WordingDiff({ before, after }: { before: string, after: string | null }) {
  if (after === null) return <p className="word-diff"><del>{before}</del> <Chip tone="bad">Removed</Chip></p>
  const draft = before.split(/\s+/)
  const revised = after.split(/\s+/)
  const lengths = Array.from({ length: draft.length + 1 }, () => new Uint32Array(revised.length + 1))
  for (let i = draft.length - 1; i >= 0; i--) {
    for (let j = revised.length - 1; j >= 0; j--) {
      lengths[i][j] = draft[i] === revised[j] ? 1 + lengths[i + 1][j + 1] : Math.max(lengths[i + 1][j], lengths[i][j + 1])
    }
  }
  const runs: { kind: "same" | "del" | "ins", words: string[] }[] = []
  let i = 0, j = 0
  while (i < draft.length || j < revised.length) {
    let kind: typeof runs[number]["kind"], word: string
    if (i < draft.length && j < revised.length && draft[i] === revised[j]) {
      kind = "same"; word = draft[i++]; j++
    } else if (i < draft.length && (j === revised.length || lengths[i + 1][j] >= lengths[i][j + 1])) {
      kind = "del"; word = draft[i++]
    } else {
      kind = "ins"; word = revised[j++]
    }
    if (runs.at(-1)?.kind !== kind) runs.push({ kind, words: [] })
    runs[runs.length - 1].words.push(word)
  }
  return <p className="word-diff">{runs.map(({ kind, words }, index) => <Fragment key={index}>
    {index > 0 && " "}{kind === "same" ? words.join(" ") : kind === "del" ? <del>{words.join(" ")}</del> : <ins>{words.join(" ")}</ins>}
  </Fragment>)}</p>
}

function markedFigures(text: string, correction: Correction) {
  const pattern = /(\d+(?:[.,]\d+)*%?)/g
  const original = new Set(correction.before.match(pattern))
  const changed = new Set(correction.after?.match(pattern)?.filter(value => !original.has(value)))
  return text.split(pattern).map((part, i) => changed.has(part) ? <mark key={i}>{part}</mark> : part)
}

function CorrectionEvidence({ correction, articles, glosses }: {
  correction: Correction, articles: Story["articles"], glosses: Brief["quote_glosses"],
}) {
  return <div className="correction-sources">
    <h4>Source evidence</h4>
    {correction.evidence.map(check => {
      const article = articles.find(item => item.id === check.article_id)!
      const cited = article.sentences.filter(sentence => check.sentence_numbers.includes(sentence.number))
      return <div className="correction-source" key={article.id}>
        <a href={article.url}>{article.outlet}</a>
        <span> · {readDepths[article.read_depth]}</span>
        {cited.map(sentence => <div key={sentence.number}>
          <blockquote cite={article.url}>
            <span className="sentence-number">Sentence {sentence.number}</span>
            <p lang={article.language}>{markedFigures(sentence.text, correction)}</p>
          </blockquote>
          <QuoteTranslation glosses={glosses} language={article.language} original={sentence.text} />
        </div>)}
        {!cited.length && <p>No source sentence cited.</p>}
        <div className="check-reason">{check.quote_check_passed && !check.number_check_passed && <Chip tone="bad">Number check failed</Chip>}
          {!check.quote_check_passed && <Chip tone="bad">Quote check failed</Chip>}
          {check.reason && <span>{check.reason}</span>}</div>
      </div>
    })}
  </div>
}

export default function Corrections({ brief }: { brief: Brief }) {
  return <section className="end" id="corrections" aria-labelledby="corrections-title" tabIndex={-1}>
    <h2 id="corrections-title">Corrected before publishing ({brief.corrections.length})</h2>
    {brief.corrections.length === 0 ? <p>No corrections in this brief.</p> :
      <div>{brief.corrections.map((entry, index) => {
        const published = brief.stories.find(item => item.id === entry.story_id)
        const story = published ?? brief.withheld_stories?.find(item => item.id === entry.story_id)
        return <article className="correction" key={index}>
          <h3>{published?.headline.text ?? "Story withheld"}</h3>
          {entry.planted && <Chip tone="warn">Planted test error</Chip>}
          <WordingDiff before={entry.before} after={entry.after} />
          {story && <CorrectionEvidence glosses={brief.quote_glosses} correction={entry} articles={story.articles} />}
        </article>
      })}</div>}
  </section>
}
