export const languages = { en: "English", ms: "Malay", zh: "Chinese" }
export const roles = { executive: "Executive", finance: "Finance", sales: "Sales" }
export const sourceTypes = { primary: "Primary", trade: "Trade", general: "General", vendor: "Vendor" }
export const readDepths = { full_text: "Full text", summary_only: "Summary only", web_search: "Web search" }
export const statuses = { ok: "OK", degraded: "Degraded", down: "Down" }
export const verdicts = { contradicted: "Contradicted", not_in_source: "Not in source", supported: "Supported by full text" }

export function fallbackName(value: string) {
  return value.split(",").map(part => {
    const depth = part.trim().replaceAll(" ", "_")
    if (Object.hasOwn(readDepths, depth)) return readDepths[depth as keyof typeof readDepths]
    return part.trim().replaceAll("_", " ").replace(/^./, letter => letter.toUpperCase())
  }).join(", ")
}
