import { useRef, useState } from "react"
import { flushSync } from "react-dom"
import type { Brief } from "./lib/brief"

const presets = [
  { id: "anchor", name: "News anchor" },
  { id: "exec60", name: "60-second executive brief" },
  { id: "podcast", name: "Podcast" },
] as const

export default function BriefAudio({ recordings }: { recordings: Brief["audio"] }) {
  const available = presets.filter(preset => recordings[preset.id])
  const [selected, setSelected] = useState(available[0]?.id)
  const player = useRef<HTMLAudioElement>(null)
  const preset = available.find(item => item.id === selected) ?? available[0]
  if (!preset) return <p className="dateline">Audio unavailable</p>

  const recording = recordings[preset.id]
  const seconds = Math.round(recording.duration_seconds)
  return <div className="brief-audio">
    <label>Audio edition{" "}
      <select value={preset.id} onChange={event => {
        const next = available.find(item => item.id === event.target.value)
        if (!next) return
        const audio = player.current
        const playing = audio && !audio.paused && !audio.ended
        flushSync(() => setSelected(next.id))
        if (playing) void audio.play().catch(() => { /* Native controls allow retry. */ })
      }}>{available.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
    </label>
    <span>{Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}</span>
    <audio ref={player} controls preload="metadata" src={recording.file} aria-label={preset.name} />
  </div>
}
