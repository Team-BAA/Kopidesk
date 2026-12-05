import type { paths } from "./api"

type CurrentBrief = paths["/desks/{desk_id}/brief"]["get"]
export type Brief = CurrentBrief["responses"][200]["content"]["application/json"]

export type ReadableDesk = paths["/desks"]["get"]["responses"][200]["content"]["application/json"][number]

const query = new URLSearchParams(location.search)
export const presenter = query.get("presenter") === "1" && !query.has("brief") && query.get("edition") !== "normal"

export function deskUrl(deskId: string, latestNormal = false) {
  const path = "/?" + new URLSearchParams({ desk: deskId })
  if (presenter) return path + "&presenter=1"
  return latestNormal ? path + "&edition=normal" : editionUrl(path)
}

// Preserve the selected edition while navigating within the same desk.
export function editionUrl(path: string, api = false) {
  const params = new URLSearchParams(location.search)
  const id = params.get("brief")
  const url = new URL(path, location.origin)
  if (id) url.searchParams.set(api ? "brief_id" : "brief", id)
  else if (params.get("edition") === "normal") url.searchParams.set("edition", "normal")
  return url.pathname + url.search + url.hash
}

export function pinnedTimeline(brief: Brief, story: Brief["stories"][number]) {
  if (!story.thread_id || !story.timeline_event_count) return []
  return brief.threads.find(thread => thread.id === story.thread_id)?.events ?? []
}

export async function getCurrentBrief(deskId: string, signal: AbortSignal): Promise<Brief> {
  const response = await fetch(editionUrl(`/desks/${encodeURIComponent(deskId)}/brief`, true), { signal })
  if (response.status === 404) throw new Error("This desk has no stored brief yet.")
  if (!response.ok) throw new Error("The stored brief could not be loaded.")
  return response.json()
}
