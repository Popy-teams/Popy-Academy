import { useState } from "react"
import { BookOpen, ChevronDown, ChevronUp, ShieldCheck } from "lucide-react"
import type { PedagogySource } from "../../lib/api-client"

type SourceCitationsProps = {
  sources?: PedagogySource[]
  grounded?: boolean
}

export default function SourceCitations({
  sources = [],
  grounded = false,
}: SourceCitationsProps) {
  const [expanded, setExpanded] = useState(false)

  if (!grounded || sources.length === 0) {
    return null
  }

  return (
    <div className="mt-2.5 border-t border-slate-100 pt-2">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-black text-emerald-700 transition hover:bg-emerald-100"
      >
        <ShieldCheck size={13} />
        <span>Source officielle ({sources.length})</span>
        {expanded ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
      </button>

      {expanded && (
        <ul className="mt-2 space-y-1.5 rounded-xl bg-slate-50 p-2.5 text-[11px] font-semibold text-slate-600">
          {sources.map((source) => (
            <li
              key={source.chunk_id}
              className="flex items-start gap-2 leading-snug"
            >
              <BookOpen
                size={13}
                className="mt-0.5 shrink-0 text-emerald-600"
              />
              <div>
                <p className="font-bold text-slate-800">{source.source_ref}</p>
                <p className="text-[10px] text-slate-500">
                  Réf. : {source.chunk_id}
                  {typeof source.score === "number"
                    ? ` · pertinence ${Math.round(source.score * 100)}%`
                    : ""}
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
