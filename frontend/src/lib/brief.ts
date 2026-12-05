import type { paths } from "./api"

type CurrentBrief = paths["/desks/{desk_id}/brief"]["get"]
export type Brief = CurrentBrief["responses"][200]["content"]["application/json"]

export async function getCurrentBrief(deskId: string, signal: AbortSignal): Promise<Brief> {
  const response = await fetch(`/desks/${encodeURIComponent(deskId)}/brief`, { signal })
  if (response.status === 404) throw new Error("This desk has no stored brief yet.")
  if (!response.ok) throw new Error("The stored brief could not be loaded.")
  return response.json()
}
