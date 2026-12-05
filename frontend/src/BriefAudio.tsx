import { useEffect, useRef, useState } from "react"
import { flushSync } from "react-dom"
import type { Brief } from "./lib/brief"

const presets = [
  { id: "anchor", name: "News anchor" },
  { id: "exec60", name: "60-second executive brief" },
  { id: "podcast", name: "Podcast" },
] as const

const voices = { original: "Original", british: "British English", american: "American English" }
type Voice = keyof typeof voices
type Recording = Brief["audio"][typeof presets[number]["id"]]
type Choices = Partial<Record<Voice, Recording>>

export default function BriefAudio({ recordings }: { recordings: Brief["audio"] }) {
  const available = presets.filter(preset => recordings[preset.id])
  const [selected, setSelected] = useState(available[0]?.id)
  const [voice, setVoice] = useState<Voice>("original")
  const [byFile, setByFile] = useState<Record<string, Choices>>({})
  const player = useRef<HTMLAudioElement>(null)
  const preset = available.find(item => item.id === selected) ?? available[0]
  const original = preset && recordings[preset.id]
  const anchor = recordings.anchor?.file, exec60 = recordings.exec60?.file, podcast = recordings.podcast?.file
  useEffect(() => {
    const controller = new AbortController()
    for (const file of [anchor, exec60, podcast]) {
      if (!file || !/^\/desks\/audio\/[0-9a-f]{64}\.wav$/.test(file)) continue
      fetch(file.slice(0, -4) + "/voices", { signal: controller.signal })
        .then(response => response.ok ? response.json() as Promise<Choices> : {})
        .then(choices => {
          if (!controller.signal.aborted) setByFile(prev => ({ ...prev, [file]: choices }))
        })
        .catch(() => { /* The original recording is already available. */ })
    }
    return () => controller.abort()
  }, [anchor, exec60, podcast])
  if (!original || !preset) return <p className="dateline">Audio unavailable</p>

  const choices: Choices = { ...byFile[original.file], original }
  const activeVoice = choices[voice] ? voice : "original"
  const recording = choices[activeVoice] ?? original
  const seconds = Math.round(recording.duration_seconds)
  function switchRecording(update: () => void) {
    const audio = player.current
    const playing = audio && !audio.paused && !audio.ended
    flushSync(update)
    if (playing) void audio.play().catch(() => { /* Native controls allow retry. */ })
  }
  return <div className="brief-audio">
    <label>Audio edition{" "}
      <select value={preset.id} onChange={event => {
        const next = available.find(item => item.id === event.target.value)
        if (next) switchRecording(() => setSelected(next.id))
      }}>{available.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select>
    </label>
    {Object.keys(choices).length > 1 && <label>Voice{" "}
      <select value={activeVoice} onChange={event => {
        const next = event.target.value as Voice
        if (choices[next]) switchRecording(() => setVoice(next))
      }}>{(Object.keys(voices) as Voice[]).filter(id => choices[id]).map(id =>
        <option key={id} value={id}>{voices[id]}</option>)}</select>
    </label>}
    <span>{Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}</span>
    <audio ref={player} controls preload="metadata" src={recording.file} aria-label={preset.name + ", " + voices[activeVoice]} />
  </div>
}
