import { useRef, useState, type FormEvent } from "react"
import { languages, type Language } from "./BriefLanguage"
import type { Brief } from "./lib/brief"
import type { components } from "./lib/api"

export default function BriefEmail({ brief, language }: { brief: Brief, language: Language }) {
  const [open, setOpen] = useState(false)
  const [sending, setSending] = useState(false)
  const [feedback, setFeedback] = useState("")
  const inFlight = useRef(false)
  const toggle = useRef<HTMLButtonElement>(null)

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (inFlight.current) return
    const recipient = String(new FormData(event.currentTarget).get("recipient")).trim()
    const payload: components["schemas"]["SendBriefEmail"] = { recipient, kind: brief.kind, language }
    inFlight.current = true
    setSending(true)
    setFeedback("")
    try {
      const url = `/desks/${encodeURIComponent(brief.desk_id)}/briefs/${encodeURIComponent(brief.id)}/email`
      const response = await fetch(url, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
      })
      if (response.status === 202) {
        setFeedback(`Email to ${recipient} accepted for delivery.`)
        setOpen(false)
        toggle.current?.focus()
      } else {
        const error = await response.json().catch(() => null)
        setFeedback(typeof error?.detail === "string" ? error.detail
          : response.status === 422 ? "Enter one valid email address." : "The server could not confirm the send.")
      }
    } catch {
      setFeedback("Connection interrupted. The delivery status is unknown.")
    } finally {
      inFlight.current = false
      setSending(false)
    }
  }

  return <div className="brief-email">
    <button type="button" ref={toggle} aria-expanded={open} aria-controls="send-email-form"
      aria-disabled={sending} onClick={() => {
        if (inFlight.current) return
        setOpen(!open)
        setFeedback("")
      }}>Send email</button>
    <div id="send-email-form" hidden={!open}>
      {open && <form onSubmit={send}>
        <label>Recipient email
          <input type="email" name="recipient" required maxLength={254} autoFocus autoComplete="email"
            disabled={sending} onChange={() => setFeedback("")} />
        </label>
        <button className="primary" type="submit" disabled={sending}>{sending ? "Sending…" : "Send brief"}</button>
        <span>{languages[language]}</span>
      </form>}
    </div>
    <p role="status">{feedback}</p>
  </div>
}
