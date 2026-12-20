import { formatBhk, formatFurnishing, formatPrice, getAqi, getPoiEntries } from '../lib/format'
import { PlaceIcon, ScoreBar, Scores } from './HouseParts'

const WEATHER = [['air', 'Air', 'aqi'], ['fog', 'Fog', 'fog'], ['rain', 'Rain', 'rain']]

// The card shows the basics plus only what the user mentioned; everything else is in HouseDetails.
export default function ListingCard({ result, rank, selected, onOpen, mode, constraints }) {
  const l = result.listing
  const ws = result.winter_score
  const weather = WEATHER.filter(([key]) => constraints?.weather_mentioned?.includes(key))
  const pois = getPoiEntries(l).filter((poi) => constraints?.wanted_places?.includes(poi.type))
  const aqi = weather.some(([key]) => key === 'air') ? getAqi(l, mode) : null
  const furnishing = formatFurnishing(l)

  return (
    <button
      type="button"
      onClick={onOpen}
      aria-haspopup="dialog"
      className={`page-enter flex h-full w-full min-w-0 flex-col rounded-2xl border bg-white/95 p-3.5 text-left shadow-[0_8px_24px_rgba(15,56,78,0.08)] transition duration-300 hover:-translate-y-0.5 hover:border-sky-300 hover:shadow-[0_16px_34px_rgba(15,56,78,0.15)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-700 ${
        selected ? 'border-sky-400 ring-2 ring-sky-100' : 'border-slate-200/80'
      }`}
    >
      <div className="flex w-full items-center justify-between gap-2">
        <span className="text-sm font-bold text-sky-800">#{rank}</span>
        <Scores winter={ws.total} match={result.match_score} />
      </div>
      <div className="mt-2 text-lg leading-tight font-extrabold tracking-tight text-sky-950">{formatPrice(result.price_inr, mode)}</div>
      <div className="mt-0.5 text-sm font-semibold text-slate-800">{l.locality}</div>
      <div className="mt-2 flex flex-wrap gap-1.5 text-xs font-medium text-slate-700">
        {l.bhk != null && <span className="rounded-full bg-slate-100 px-2 py-0.5">{formatBhk(l.bhk)}</span>}
        {furnishing && <span className="rounded-full bg-slate-100 px-2 py-0.5">{furnishing}</span>}
      </div>

      {(weather.length > 0 || pois.length > 0 || result.area_km != null) && (
        <div className="mt-3 w-full space-y-1.5 border-t border-slate-100 pt-2.5 text-xs text-slate-600">
          {weather.map(([key, label, score]) => <ScoreBar key={key} label={label} value={ws[score]} />)}
          {aqi && <div>{aqi.label}: <span className="font-semibold text-slate-800">{aqi.value}</span></div>}
          {result.area_km != null && (
            <div className="flex gap-1.5">
              <PlaceIcon type="area" />
              <span><b className="font-semibold text-slate-800">{result.area_km} km</b> from {constraints.near_locality}</span>
            </div>
          )}
          {pois.map((poi) => (
            <div key={poi.type} className="flex gap-1.5">
              <PlaceIcon type={poi.type} />
              <span className="min-w-0"><b className="font-semibold text-slate-800">{poi.distance} km</b> to {poi.name}</span>
            </div>
          ))}
        </div>
      )}

      {result.tradeoff_summary && (
        <div className="mt-3 w-full rounded-xl bg-cyan-50/70 px-2.5 py-2">
          <div className="text-xs font-bold text-cyan-800">Why this home</div>
          <p className="mt-0.5 text-[13px] leading-[1.15rem] text-slate-700">{result.tradeoff_summary}</p>
        </div>
      )}
    </button>
  )
}
