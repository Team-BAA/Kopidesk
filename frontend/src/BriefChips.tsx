import type { ReactNode } from "react"
import { storyWording, type Language } from "./BriefLanguage"
import type { Brief } from "./lib/brief"

type Story = Brief["stories"][number]
type Tone = "neutral" | "ok" | "warn" | "bad"
const definitions = {
  confirmed: "Primary source.",
  reported: "Press reporting, full text checked.",
  unconfirmed: "Single source, or summary or web search only.",
}

export function Chip({ children, tone = "neutral", icon, title }: {
  children: ReactNode, tone?: Tone, icon?: string, title?: string,
}) {
  return <span className={`chip chip-${tone}`} title={title}>
    {icon && <span aria-hidden="true">{icon}</span>}{children}
  </span>
}

export function StoryLabel({ story, language }: { story: Story, language: Language }) {
  return <Chip tone={story.label === "unconfirmed" ? "warn" : "neutral"} title={definitions[story.label]}>
    {storyWording[language][story.label]}
  </Chip>
}

export function ClaimCount({ story, language }: { story: Story, language: Language }) {
  const checked = story.checked_claim_count
  const total = story.claims.length
  const tone = checked === 0 ? "bad" : checked === total ? "ok" : "warn"
  return <Chip tone={tone} icon={{ ok: "✓", warn: "!", bad: "✗" }[tone]}>
    {storyWording[language].checked(checked, total)}
  </Chip>
}

export function ScorePill({ verdict }: { verdict?: "accept" | "reject" }) {
  if (!verdict) return <Chip tone="warn">Pending</Chip>
  return verdict === "accept" ? <Chip tone="ok">Accept</Chip> : <Chip tone="bad">Reject</Chip>
}

export function EditionRibbon({ kind }: { kind: Brief["kind"] }) {
  if (kind === "normal") return null
  return <p className="edition-ribbon">Test edition · {kind === "outage_test" ? "Simulated outage" : "Planted error"}</p>
}
