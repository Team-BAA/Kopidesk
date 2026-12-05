import { useEffect, useMemo, useRef, useState } from "react"
import SegmentedControl from "./SegmentedControl"
import type { Brief } from "./lib/brief"

export const languages = {
  en: "English (original)", ms: "Bahasa Melayu",
  "cmn-Hans": "Mandarin · 简体中文", "yue-Hant": "Cantonese · 廣東話",
} as const
export type Language = keyof typeof languages
const languageOptions = (Object.keys(languages) as Language[]).map(id => ({ id, name: languages[id] }))
export const notices = {
  ms: "Terjemahan daripada ringkasan bahasa Inggeris yang telah disemak.",
  "cmn-Hans": "这是经核查的英文简报的译本。",
  "yue-Hant": "呢份係經過核實嘅英文簡報嘅譯本。",
}
export const storyWording = {
  en: { confirmed: "Confirmed", reported: "Reported", unconfirmed: "Unconfirmed", why: "Why it matters",
    analysis: "Analysis", checked: (n: number, total: number) => `${n} of ${total} claims checked` },
  ms: { confirmed: "Disahkan", reported: "Dilaporkan", unconfirmed: "Belum disahkan", why: "Mengapa perkara ini penting",
    analysis: "Analisis", checked: (n: number, total: number) => `${n} daripada ${total} dakwaan telah disemak` },
  "cmn-Hans": { confirmed: "已证实", reported: "据报道", unconfirmed: "尚未证实", why: "为什么重要",
    analysis: "分析", checked: (n: number, total: number) => `共 ${total} 项陈述，已核查 ${n} 项` },
  "yue-Hant": { confirmed: "已證實", reported: "據報", unconfirmed: "未經證實", why: "點解重要",
    analysis: "分析", checked: (n: number, total: number) => `共 ${total} 項陳述，已核實 ${n} 項` },
}
export function requestedLanguage(): Language {
  const value = new URLSearchParams(location.search).get("language")
  return value && Object.hasOwn(languages, value) ? value as Language : "en"
}
export function translationPath(brief: Brief, locale: Language) {
  return "/desks/" + encodeURIComponent(brief.desk_id) + "/briefs/" + encodeURIComponent(brief.id)
    + "/translations/" + encodeURIComponent(locale)
}
type Status = "loading" | "ready" | "missing" | "preparing" | "error"

export function useBriefLanguage(original: Brief) {
  const [language, select] = useState<Language>(requestedLanguage)
  const [stored, setStored] = useState<{ path: string, snapshot: string, edition: Brief }>()
  const [status, setStatus] = useState<Status>("loading")
  const pending = useRef<AbortController | null>(null)
  const path = original.kind === "normal" && language !== "en" ? translationPath(original, language) : ""
  // A corrected snapshot can keep its brief ID. Re-read its translation when the underlying content changes.
  const snapshot = useMemo(() => path && JSON.stringify(original, (key, value) =>
    key === "audio" || key === "quote_glosses" || key === "run_metrics" ? undefined : value), [original, path])
  useEffect(() => {
    setStored(undefined)
    setStatus("loading")
    if (!path) return
    const controller = new AbortController()
    pending.current = controller
    fetch(path, { signal: controller.signal }).then(async response => {
      if (controller.signal.aborted) return
      if (response.status === 404) { setStatus("missing"); return }
      if (!response.ok) throw new Error()
      const edition: Brief = await response.json()
      if (!controller.signal.aborted) { setStored({ path, snapshot, edition }); setStatus("ready") }
    }).catch(() => { if (!controller.signal.aborted) setStatus("error") })
    return () => pending.current?.abort()
  }, [path, snapshot])
  async function prepare() {
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    setStatus("preparing")
    try {
      const response = await fetch(path, { method: "POST", signal: controller.signal })
      if (!response.ok) throw new Error()
      const edition: Brief = await response.json()
      if (!controller.signal.aborted) { setStored({ path, snapshot, edition }); setStatus("ready") }
    } catch {
      if (!controller.signal.aborted) setStatus("error")
    }
  }
  function choose(next: Language) {
    const url = new URL(location.href)
    if (next === "en") url.searchParams.delete("language")
    else url.searchParams.set("language", next)
    history.replaceState(null, "", url)
    select(next)
  }
  const edition = stored?.path === path && stored.snapshot === snapshot ? stored.edition : undefined
  return { language, choose, edition, status, prepare }
}

export default function BriefLanguage({ state }: { state: ReturnType<typeof useBriefLanguage> }) {
  const { language, choose, edition, status, prepare } = state
  return <div className="brief-language">
    <SegmentedControl label="Brief language" options={languageOptions} selected={language} onSelect={choose} />
    {language !== "en" && <>
      {edition && <p lang={language}>{notices[language]}</p>}
      {status === "loading" && <span role="status">Looking for the saved translation…</span>}
      {status === "preparing" && <span role="status">Preparing {languages[language]}…</span>}
      {status === "missing" && <span>Showing English until this translation is prepared.</span>}
      {status === "error" && <span role="alert">Couldn’t load this translation. Please retry.</span>}
      {status === "ready" && edition && !edition.audio.anchor && <span>The written translation is ready. Audio is unavailable.</span>}
      {(status === "missing" || status === "error" || (status === "ready" && !edition?.audio.anchor)) &&
        <button onClick={() => void prepare()}>{edition ? "Prepare audio" : "Prepare translation and audio"}</button>}
    </>}
  </div>
}
