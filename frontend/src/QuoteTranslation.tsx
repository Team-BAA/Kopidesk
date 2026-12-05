import { Chip } from "./BriefChips"
import type { Brief } from "./lib/brief"

export default function QuoteTranslation({ glosses, language, original }: {
  glosses: Brief["quote_glosses"], language?: string, original: string,
}) {
  if (language !== "ms" && language !== "zh") return null
  const english = glosses?.[language]?.[original]
  return typeof english === "string" && <p className="quote-translation" lang="en">
    <Chip>Translation</Chip> {english}
  </p>
}
