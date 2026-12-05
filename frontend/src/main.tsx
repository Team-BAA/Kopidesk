import { useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import { getCurrentBrief, type Brief } from "./lib/brief"
import "./index.css"

const dateFormat = new Intl.DateTimeFormat("en-MY", {
  dateStyle: "long", timeZone: "Asia/Kuala_Lumpur",
})

function BriefPage() {
  const [brief, setBrief] = useState<Brief | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    const controller = new AbortController()
    getCurrentBrief("sample-data-centres", controller.signal)
      .then(setBrief)
      .catch((cause: Error) => {
        if (!controller.signal.aborted) setError(cause.message)
      })
    return () => controller.abort()
  }, [])

  return (
    <main className="mx-auto max-w-3xl px-5 py-10 sm:px-10 sm:py-16">
      <header className="border-y border-stone-400 py-4">
        <p className="text-sm font-semibold text-teal-800">Industry Desk</p>
        <h1 className="mt-2 font-serif text-4xl leading-tight">{brief?.desk_name ?? "Daily brief"}</h1>
        {brief && <p className="mt-3 text-sm text-stone-600">
          <time dateTime={brief.run_at}>{dateFormat.format(new Date(brief.run_at))}</time>
          {" · "}{brief.stories.length} {brief.stories.length === 1 ? "story" : "stories"}
        </p>}
      </header>
      {error ? <p role="alert" className="mt-8">{error}</p> :
        !brief ? <p role="status" className="mt-8">Loading the stored brief…</p> : <>
          {brief.stories.length === 0 && <p className="mt-8">No stories in this brief.</p>}
          {brief.stories.map(story => (
            <article key={story.id} className="border-b border-stone-300 py-6">
              <p className="text-sm text-stone-600">
                <span className="font-semibold capitalize">{story.label}</span>
                {" · "}{story.checked_claim_count} of {story.claims.length} claims checked
              </p>
              <h2 className="my-2 font-serif text-2xl">{story.headline.text}</h2>
              {story.summary.map((line, index) => <p key={index} className="mt-1 leading-relaxed">{line.text}</p>)}
            </article>
          ))}
          <footer className="mt-6 text-sm leading-relaxed text-stone-600">{brief.coverage_footer}</footer>
        </>}
    </main>
  )
}

createRoot(document.getElementById("root")!).render(<BriefPage />)
