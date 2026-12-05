import { useEffect, useRef, useState } from "react"
import { flushSync } from "react-dom"
import SegmentedControl from "./SegmentedControl"
import type { Brief } from "./lib/brief"

const presets = [
  { id: "anchor", name: "News anchor" },
  { id: "exec60", name: "60-second exec" },
  { id: "podcast", name: "Podcast" },
] as const

const voices = [
  { id: "original", name: "Original" },
  { id: "british", name: "British English" },
  { id: "american", name: "American English" },
] as const
type Voice = typeof voices[number]["id"]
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
  if (!original || !preset) return <p className="brief-audio brief-audio-empty">No audio for this brief</p>

  const choices: Choices = { ...byFile[original.file], original }
  const availableVoices = voices.filter(option => choices[option.id])
  const activeVoice = availableVoices.find(option => option.id === voice) ?? voices[0]
  const recording = choices[activeVoice.id] ?? original
  function switchRecording(update: () => void) {
    const audio = player.current
    const playing = audio && !audio.paused && !audio.ended
    flushSync(update)
    if (playing) void audio.play().catch(() => { /* Native controls allow retry. */ })
  }
  return <div className="brief-audio">
    <SegmentedControl label="Audio edition" options={available} selected={preset.id}
      onSelect={id => switchRecording(() => setSelected(id))} />
    {availableVoices.length > 1 && <SegmentedControl label="Accent" options={availableVoices} selected={activeVoice.id}
      onSelect={id => switchRecording(() => setVoice(id))} />}
    <div className="audio-playback">
      <div className="audio-caption">AI-generated narration</div>
      <audio ref={player} controls preload="metadata" src={recording.file} aria-label={preset.name + ", " + activeVoice.name} />
    </div>
  </div>
}
