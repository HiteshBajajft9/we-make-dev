import { formatPrice, formatWinterBasis, getPoiEntries, scoreTone } from '../lib/format'

function Bar({ label, value }) {
  const tone = scoreTone(value)
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-9 text-slate-500">{label}</span>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-100">
      <div className="score-bar-fill h-1.5 rounded-full" style={{ width: `${value}%`, background: tone.hex }} />
      </div>
      <span className="w-7 text-right tabular-nums text-slate-600">{value}</span>
    </div>
  )
}

export default function ListingCard({ result, rank, selected, onSelect, mode }) {
  const l = result?.listing || {}
  const ws = result?.winter_score || { total: 50, aqi: 50, fog: 50, rain: 50 }
  const tone = scoreTone(ws.total)
  const poiEntries = getPoiEntries(l)
  const winterBasis = formatWinterBasis(ws.basis)
  const matchScore = Number(result?.match_score)

  return (
    <button
      type="button"
      onClick={onSelect}
      className={`page-enter w-full rounded-[22px] border bg-white/95 p-4 text-left shadow-[0_10px_30px_rgba(15,56,78,0.08)] transition duration-300 hover:-translate-y-1 hover:border-sky-200 hover:shadow-[0_20px_44px_rgba(15,56,78,0.15)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-700 sm:p-5 ${
        selected ? 'border-sky-400 ring-2 ring-sky-100 shadow-[0_14px_38px_rgba(14,116,144,0.13)]' : 'border-slate-200/80'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="mb-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
            <span className="font-bold tracking-wide text-sky-800 uppercase">#{rank}</span>
            <span className="text-slate-500">{l.locality}</span>
          </div>
          <div className="truncate text-base font-semibold tracking-tight text-slate-900">{l.title}</div>
          <div className="mt-2 text-2xl leading-none font-extrabold tracking-tight text-sky-950 sm:text-[27px]">
            {formatPrice(result.price_inr, mode)}
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5 text-xs font-medium text-slate-600">
            {l.bhk != null && <span className="rounded-full bg-slate-100 px-2.5 py-1">{l.bhk} BHK</span>}
            {l.furnishing && !l.is_furnished && <span className="rounded-full bg-slate-100 px-2.5 py-1">{l.furnishing.replaceAll('_', ' ')}</span>}
            {l.is_furnished && <span className="rounded-full bg-cyan-50 px-2.5 py-1 text-cyan-800">Furnished</span>}
          </div>
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1.5">
          <div className={`min-w-14 rounded-2xl px-3 py-2.5 text-center shadow-sm ring-1 ring-black/[0.03] ${tone.bg}`}>
            <div className={`text-lg leading-tight font-bold tabular-nums ${tone.text}`}>{ws.total}</div>
            <div className={`text-[10px] font-medium uppercase ${tone.text}`}>Winter</div>
          </div>
          {result?.match_score != null && Number.isFinite(matchScore) && (
            <div className="rounded-lg border border-sky-100 bg-sky-50 px-2 py-1 text-right">
              <span className="block text-[9px] font-bold tracking-wide text-sky-700 uppercase">Match</span>
              <span className="text-sm leading-none font-bold tabular-nums text-sky-950">{Math.round(matchScore)}%</span>
            </div>
          )}
        </div>
      </div>

      <div className="mt-3 space-y-1">
        <Bar label="Air" value={ws.aqi} />
        <Bar label="Fog" value={ws.fog} />
        <Bar label="Rain" value={ws.rain} />
      </div>

      {winterBasis && (
        <div className="mt-2 text-[10px] font-medium tracking-wide text-slate-400 uppercase">
          Winter data · {winterBasis}
        </div>
      )}

      {poiEntries.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {poiEntries.map((poi) => (
            <span
              key={poi.type}
              className="rounded-full border border-slate-200 bg-slate-50 px-2 py-1 text-xs text-slate-600"
              title={`${poi.label}: ${poi.name}${poi.distance == null ? '' : ` (${poi.distance} km)`}`}
            >
              {poi.label}: {poi.name}{poi.distance == null ? '' : ` · ${poi.distance} km`}
            </span>
          ))}
        </div>
      )}
      {result.tradeoff_summary && (
        <p className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700">{result.tradeoff_summary}</p>
      )}
    </button>
  )
}
