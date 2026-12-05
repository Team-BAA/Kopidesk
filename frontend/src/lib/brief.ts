import type { paths } from "./api"

type CurrentBrief = paths["/desks/{desk_id}/brief"]["get"]
export type Brief = CurrentBrief["responses"][200]["content"]["application/json"]

export type ReadableDesk = paths["/desks"]["get"]["responses"][200]["content"]["application/json"][number]
const normalEdition = new URLSearchParams(location.search).get("edition") === "normal"
export const editionQuery = normalEdition ? "?edition=normal" : ""

export function deskUrl(deskId: string, normal = normalEdition) {
  const params = new URLSearchParams({ desk: deskId })
  if (normal) params.set("edition", "normal")
  return "/?" + params
}

export function pinnedTimeline(brief: Brief, story: Brief["stories"][number]) {
  if (!story.thread_id || !story.timeline_event_count) return []
  return brief.threads.find(thread => thread.id === story.thread_id)?.events ?? []
}

export async function getCurrentBrief(deskId: string, signal: AbortSignal): Promise<Brief> {
  const response = await fetch(`/desks/${encodeURIComponent(deskId)}/brief` + editionQuery, { signal })
  if (response.status === 404) throw new Error("This desk has no stored brief yet.")
  if (!response.ok) throw new Error("The stored brief could not be loaded.")
  return response.json()
}
