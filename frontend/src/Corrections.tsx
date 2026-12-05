import type { Brief } from "./lib/brief"
import QuoteTranslation from "./QuoteTranslation"

type Story = Brief["stories"][number]
type Correction = Brief["corrections"][number]

function CorrectionEvidence({ evidence, articles, glosses }: {
  evidence: Correction["evidence"], articles: Story["articles"], glosses: Brief["quote_glosses"],
}) {
  return <div className="correction-sources">
    <h4>Source evidence</h4>
    {evidence.map(check => {
      const article = articles.find(item => item.id === check.article_id)!
      const cited = article.sentences.filter(sentence => check.sentence_numbers.includes(sentence.number))
      return <div className="correction-source" key={article.id}>
        <a href={article.url}>{article.outlet}</a>
        {article.read_depth === "summary_only" && <span> · Summary only</span>}
        {article.read_depth === "web_search" && <span> · Web search</span>}
        {cited.map(sentence => <div key={sentence.number}>
          <blockquote cite={article.url}>
            <span className="sentence-number">Sentence {sentence.number}</span>
            <p lang={article.language}>{sentence.text}</p>
          </blockquote>
          <QuoteTranslation glosses={glosses} language={article.language} original={sentence.text} />
        </div>)}
        {!cited.length && <p>No source sentence cited.</p>}
        {!!cited.length && !check.quote_check_passed && <p>Quote check did not pass.</p>}
        {check.reason && <p className="correction-reason">{check.reason}</p>}
      </div>
    })}
  </div>
}

export default function Corrections({ brief }: { brief: Brief }) {
  return <section className="end" id="corrections" aria-labelledby="corrections-title" tabIndex={-1}>
    <h2 id="corrections-title">Corrections</h2>
    {brief.corrections.length === 0 ? <p>No corrections in this brief.</p> :
      <div>{brief.corrections.map((entry, index) => {
        const published = brief.stories.find(item => item.id === entry.story_id)
        const story = published ?? brief.withheld_stories?.find(item => item.id === entry.story_id)
        return <article className="correction" key={index}>
          <h3>{published?.headline.text ?? "Story withheld"}</h3>
          {entry.planted && <small>Test correction</small>}
          <dl className="correction-wording">
            <div><dt>Draft claim</dt><dd>{entry.before}</dd></div>
            <div><dt>{entry.after === null ? "Removed" : "Corrected"}</dt>
              <dd>{entry.after ?? "Left out of the published brief."}</dd></div>
          </dl>
          {story && <CorrectionEvidence glosses={brief.quote_glosses} evidence={entry.evidence} articles={story.articles} />}
        </article>
      })}</div>}
  </section>
}
