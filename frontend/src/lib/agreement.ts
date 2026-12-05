import type { Brief } from "./brief"

type Story = Brief["stories"][number]
type Article = Story["articles"][number]
type CheckedWording = Pick<Story["claims"][number], "text" | "evidence">

export function sourceAgreement(articles: Article[], claims: CheckedWording[]) {
  const byId = new Map(articles.map(article => [article.id, article]))
  const agreeing = new Map<string, string>()
  const differing = new Set<string>()
  const conflicts: { wording: string, article: Article, sentences: Article["sentences"] }[] = []
  let assessed = 0
  for (const claim of claims) {
    for (const check of claim.evidence) {
      const article = byId.get(check.article_id)
      if (!article || check.status === "pending") continue
      assessed++
      if (!check.quote_check_passed) continue
      if (check.verdict === "contradicted") {
        differing.add(article.source_id)
        conflicts.push({ wording: claim.text, article,
          sentences: article.sentences.filter(sentence => check.sentence_numbers.includes(sentence.number)) })
      } else if (check.verdict === "supported" && check.number_check_passed && article.read_depth === "full_text") {
        agreeing.set(article.source_id, article.outlet)
      }
    }
  }
  for (const id of differing) agreeing.delete(id)
  const label = assessed === 0 ? "No source assessments recorded"
    : `${agreeing.size} ${agreeing.size === 1 ? "source agrees" : "sources agree"}, ${differing.size} ${differing.size === 1 ? "differs" : "differ"}`
  return { label, agreeing, conflicts, partial: assessed > 0 && assessed < claims.length * articles.length }
}
