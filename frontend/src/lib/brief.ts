import type { paths } from "./api"

type CurrentBrief = paths["/desks/{desk_id}/brief"]["get"]
export type Brief = CurrentBrief["responses"][200]["content"]["application/json"]

// Carry the collected edition through brief navigation and evidence requests.
export function editionUrl(path: string, api = false) {
  const id = new URLSearchParams(location.search).get("brief")
  if (!id) return path
  const url = new URL(path, location.origin)
  url.searchParams.set(api ? "brief_id" : "brief", id)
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
