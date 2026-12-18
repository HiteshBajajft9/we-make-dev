import { formatPrice, getPoiEntries, scoreTone } from '../lib/format'

function Bar({ label, value }) {
  const tone = scoreTone(value)
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-9 text-slate-500">{label}</span>
      <div className="h-1.5 flex-1 rounded-full bg-slate-100">
        <div className="h-1.5 rounded-full" style={{ width: `${value}%`, background: tone.hex }} />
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

  return (
    <button
      type="button"
      onClick={onSelect}
      className={`w-full rounded-xl border bg-white p-4 text-left transition hover:shadow-md ${
        selected ? 'border-sky-500 ring-2 ring-sky-200' : 'border-slate-200'
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="text-xs text-slate-500">#{rank} · {l.locality}</div>
          <div className="truncate font-semibold">{l.title}</div>
          <div className="mt-0.5 text-sm text-slate-700">
            {formatPrice(result.price_inr, mode)}
            {' · '}{l.bhk} BHK{l.is_furnished ? ' · Furnished' : ''}
          </div>
        </div>
        <div className={`shrink-0 rounded-lg px-2.5 py-1 text-center ${tone.bg}`}>
          <div className={`text-lg leading-tight font-bold tabular-nums ${tone.text}`}>{ws.total}</div>
          <div className={`text-[10px] font-medium uppercase ${tone.text}`}>Winter</div>
        </div>
      </div>

      <div className="mt-3 space-y-1">
        <Bar label="Air" value={ws.aqi} />
        <Bar label="Fog" value={ws.fog} />
        <Bar label="Rain" value={ws.rain} />
      </div>

      {poiEntries.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {poiEntries.map((poi) => (
            <span
              key={poi.type}
              className="rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-600"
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
