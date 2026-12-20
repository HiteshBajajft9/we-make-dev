import { formatBhk, formatFurnishing, formatPrice, getAqi, getPoiEntries, scoreTone } from '../lib/format'
import { PlaceIcon, ScoreBar, Scores } from './HouseParts'

const WEATHER = [['air', 'Air', 'aqi'], ['fog', 'Fog', 'fog'], ['rain', 'Rain', 'rain']]

// The card shows the basics plus only what the user mentioned; everything else is in HouseDetails.
export default function ListingCard({ result, rank, ribbon, selected, onOpen, mode, constraints }) {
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
      className={`page-enter flex h-full w-full min-w-0 flex-col relative overflow-hidden rounded-2xl border bg-white p-4 pt-5 text-left text-ink/85 shadow-[0_10px_28px_rgba(94,66,28,0.14)] transition duration-300 hover:-translate-y-0.5 hover:bg-white hover:shadow-[0_18px_40px_rgba(94,66,28,0.14)] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brick ${
        selected ? 'border-ink' : ribbon ? 'border-brick/60' : 'border-ink/12 hover:border-ink/35'
      }`}
    >
      <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1.5" style={{ background: scoreTone(ws.total).hex }} />
      <div className="flex w-full items-center justify-between gap-2">
        {ribbon
          ? <span className="rounded-full bg-brick px-2.5 py-1 text-xs font-bold text-white">★ {ribbon}</span>
          : <span className="text-sm font-bold text-brick">#{rank}</span>}
        <Scores winter={ws.total} match={result.match_score} />
      </div>
      <div className="mt-2 text-xl leading-tight font-display font-semibold tracking-tight text-ink lining-nums">{formatPrice(result.price_inr, mode)}</div>
      <div className="mt-0.5 text-sm font-semibold text-ink/85">{l.locality}</div>
      <div className="mt-2 flex flex-wrap gap-1.5 text-xs font-medium text-ink/85">
        {l.bhk != null && <span className="rounded-full bg-ink/[0.07] px-2 py-0.5">{formatBhk(l.bhk)}</span>}
        {furnishing && <span className="rounded-full bg-ink/[0.07] px-2 py-0.5">{furnishing}</span>}
      </div>

      {(weather.length > 0 || pois.length > 0 || result.area_km != null) && (
        <div className="mt-3 w-full space-y-1.5 border-t border-ink/12 pt-2.5 text-xs text-ink/75">
          {weather.map(([key, label, score]) => <ScoreBar key={key} label={label} value={ws[score]} />)}
          {aqi && <div>{aqi.label}: <span className="font-semibold text-ink">{aqi.value}</span></div>}
          {result.area_km != null && (
            <div className="flex gap-1.5">
              <PlaceIcon type="area" />
              <span><b className="font-semibold text-ink">{result.area_km} km</b> from {constraints.near_locality}</span>
            </div>
          )}
          {pois.map((poi) => (
            <div key={poi.type} className="flex gap-1.5">
              <PlaceIcon type={poi.type} />
              <span className="min-w-0"><b className="font-semibold text-ink">{poi.distance} km</b> to {poi.name}</span>
            </div>
          ))}
        </div>
      )}

      {result.tradeoff_summary && (
        <div className="mt-3 w-full rounded-xl bg-paper px-2.5 py-2">
          <div className="text-xs font-bold text-brick">Why this home</div>
          <p className="mt-0.5 text-[13px] leading-[1.15rem] text-ink/85">{result.tradeoff_summary}</p>
        </div>
      )}
    </button>
  )
}
