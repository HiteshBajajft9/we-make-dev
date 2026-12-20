import { formatBhk, formatPrice, formatWinterBasis, getPoiEntries, scoreTone } from '../lib/format'

function PoiIcon({ type }) {
  return (
    <svg
      aria-hidden="true"
      className="h-4 w-4 shrink-0"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {type === 'hospital' && (
        <>
          <path d="M5 21V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16M3 21h18" />
          <path d="M12 6v6m-3-3h6M9 16h.01M15 16h.01" />
        </>
      )}
      {type === 'station' && (
        <>
          <path d="M7 3h10a3 3 0 0 1 3 3v8a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V6a3 3 0 0 1 3-3Z" />
          <path d="M4 12h16M8 21l4-3 4 3M8 8h.01M16 8h.01" />
        </>
      )}
      {type === 'park' && (
        <>
          <path d="m12 3 6 8h-4l4 5h-5v5h-2v-5H6l4-5H6l6-8Z" />
        </>
      )}
    </svg>
  )
}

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
  const actualAqi = mode === '1_month'
    ? l.winter_live?.current_aqi
    : l.winter_historical?.avg_aqi
  const hasActualAqi = typeof actualAqi === 'number' && Number.isFinite(actualAqi)
  const aqiLabel = mode === '1_month' ? 'Current AQI' : '3-year avg AQI'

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
          <div className="line-clamp-2 text-base font-semibold tracking-tight text-slate-900 sm:line-clamp-none sm:truncate">{l.title}</div>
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

      <div className="mt-3 flex items-center justify-between gap-3 rounded-xl border border-sky-100 bg-sky-50/70 px-3 py-2.5">
        <span className="text-xs font-medium text-slate-500">Price</span>
        <span className="text-xl leading-none font-extrabold tracking-tight text-sky-950 sm:text-2xl">
          {formatPrice(result.price_inr, mode)}
        </span>
      </div>

      <div className="mt-2 flex flex-wrap gap-1.5 text-xs font-medium text-slate-600">
        {l.bhk != null && <span className="rounded-full bg-slate-100 px-2.5 py-1">{formatBhk(l.bhk)}</span>}
        {typeof l.furnishing === 'string' && l.furnishing && !l.is_furnished && <span className="rounded-full bg-slate-100 px-2.5 py-1">{l.furnishing.replaceAll('_', ' ')}</span>}
        {l.is_furnished && <span className="rounded-full bg-cyan-50 px-2.5 py-1 text-cyan-800">Furnished</span>}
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

      {(poiEntries.length > 0 || hasActualAqi) && (
        <div className="mt-3 grid grid-cols-2 gap-2">
          {hasActualAqi && (
            <div className="min-w-0 rounded-xl border border-sky-100/80 bg-sky-50/50 px-2.5 py-2 text-slate-600">
              <div className="text-[10px] font-semibold tracking-wide text-slate-500 uppercase">{aqiLabel}</div>
              <div className="mt-1 text-xs font-semibold tabular-nums text-slate-800">{actualAqi}</div>
            </div>
          )}
          {poiEntries.map((poi) => (
            <div
              key={poi.type}
              className="min-w-0 rounded-xl border border-sky-100/80 bg-sky-50/50 px-2.5 py-2 text-slate-600"
              title={`${poi.label}: ${poi.name}${poi.distance == null ? '' : ` (${poi.distance} km)`}`}
            >
              <div className="flex items-center gap-1.5 text-[10px] font-semibold tracking-wide text-slate-500 uppercase">
                <span className="text-sky-700"><PoiIcon type={poi.type} /></span>
                {poi.label}
              </div>
              <div className="mt-1 line-clamp-2 text-xs font-semibold text-slate-800 sm:line-clamp-none sm:truncate">{poi.name}</div>
              <div className="mt-0.5 text-[11px] tabular-nums text-slate-500">{poi.distance} km</div>
            </div>
          ))}
        </div>
      )}

      {typeof result?.tradeoff_summary === 'string' && result.tradeoff_summary && (
        <div className="mt-3 rounded-xl border border-cyan-100 bg-cyan-50/60 px-3 py-2.5">
          <div className="text-[10px] font-bold tracking-wide text-cyan-800 uppercase">Why this home</div>
          <p className="mt-1 text-sm leading-5 text-slate-700">{result.tradeoff_summary}</p>
        </div>
      )}
    </button>
  )
}
