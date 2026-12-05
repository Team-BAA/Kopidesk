import { useEffect, useRef, useState, type RefObject } from "react"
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

function clock(seconds: number) {
  const time = Math.floor(seconds)
  return Math.floor(time / 60) + ":" + String(time % 60).padStart(2, "0")
}

function Playback({ recording, player, label }: {
  recording?: Recording, player: RefObject<HTMLAudioElement | null>, label: string,
}) {
  const [elapsed, setElapsed] = useState(0)
  const [duration, setDuration] = useState(recording?.duration_seconds ?? 0)
  const [playing, setPlaying] = useState(false)
  const [failed, setFailed] = useState(false)
  function togglePlayback() {
    const audio = player.current
    if (!audio) return
    if (playing && !failed) {
      audio.pause()
      return
    }
    if (failed) {
      setFailed(false)
      audio.load()
    }
    void audio.play().catch((error: DOMException) => {
      if (error.name !== "AbortError") setFailed(true)
    })
  }
  return <div className="audio-playback">
    <div className="audio-caption">AI-generated voice</div>
    {recording && <audio ref={player} preload="metadata" src={recording.file} aria-label={label}
      onDurationChange={event => { if (Number.isFinite(event.currentTarget.duration)) setDuration(event.currentTarget.duration) }}
      onTimeUpdate={event => setElapsed(event.currentTarget.currentTime)}
      onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)}
      onError={() => setFailed(true)} />}
    <div className="transport">
      <button type="button" disabled={!recording} aria-label={(failed ? "Retry " : playing ? "Pause " : "Play ") + label}
        onClick={togglePlayback}>
        {failed ? "↻" : playing ? "Ⅱ" : "▶"}</button>
      <input aria-label="Playback position" aria-valuetext={clock(elapsed) + " of " + clock(duration)} type="range"
        min="0" max={duration} step="0.1" value={Math.min(duration, elapsed)} disabled={!recording || failed || !duration}
        onChange={event => { if (player.current) player.current.currentTime = Number(event.target.value) }} />
      <span>{!recording ? "No audio for this brief" : failed ? "Recording unavailable · Retry" : clock(elapsed) + " / " + clock(duration)}</span>
    </div>
  </div>
}

export default function BriefAudio({ recordings, translated = false }: { recordings: Brief["audio"], translated?: boolean }) {
  const available = presets.filter(preset => recordings[preset.id])
  const [selected, setSelected] = useState(available[0]?.id)
  const [voice, setVoice] = useState<Voice>("original")
  const [byFile, setByFile] = useState<Record<string, Choices>>({})
  const player = useRef<HTMLAudioElement>(null)
  const preset = available.find(item => item.id === selected) ?? available[0]
  const original = preset && recordings[preset.id]
  const anchor = recordings.anchor?.file, exec60 = recordings.exec60?.file, podcast = recordings.podcast?.file
  useEffect(() => {
    if (translated) return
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
  }, [anchor, exec60, podcast, translated])
  if (!original || !preset) return <div className="brief-audio"><Playback player={player} label="brief audio" /></div>

  const choices: Choices = { ...byFile[original.file], original }
  const availableVoices = voices.filter(option => choices[option.id])
  const activeVoice = availableVoices.find(option => option.id === voice) ?? voices[0]
  const recording = choices[activeVoice.id] ?? original
  function switchRecording(update: () => void) {
    const audio = player.current
    const playing = audio && !audio.paused && !audio.ended
    flushSync(update)
    if (playing) void player.current?.play().catch(() => { /* Playback can be resumed manually. */ })
  }
  return <div className="brief-audio">
    <SegmentedControl label="Audio edition" options={available} selected={preset.id}
      onSelect={id => switchRecording(() => setSelected(id))} />
    {availableVoices.length > 1 && <div className="accent-select"><label htmlFor="brief-accent">Accent</label>
      <select id="brief-accent" value={activeVoice.id} onChange={event => switchRecording(() => setVoice(event.target.value as Voice))}>
        {availableVoices.map(choice => <option key={choice.id} value={choice.id}>{choice.name}</option>)}
      </select></div>}
    <Playback key={recording.file} recording={recording} player={player} label={preset.name + ", " + activeVoice.name} />
  </div>
}
