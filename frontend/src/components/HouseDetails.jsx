import { useLayoutEffect, useRef } from 'react'
import { formatBhk, formatFurnishing, formatPrice, formatWinterBasis, getAqi, getPoiEntries } from '../lib/format'
import { PlaceIcon, ScoreBar, Scores } from './HouseParts'

function Section({ title, note, children }) {
  return (
    <section className="border-t border-slate-100 px-5 py-4">
      <h3 className="text-sm font-bold text-slate-900">{title}</h3>
      {note && <p className="text-xs text-slate-500">{note}</p>}
      <div className="mt-2.5">{children}</div>
    </section>
  )
}

function Facts({ items }) {
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5 text-sm">
      {items.filter(([, value]) => value != null && value !== '').map(([label, value]) => (
        <div key={label}>
          <dt className="text-xs text-slate-500">{label}</dt>
          <dd className="font-semibold text-slate-800">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

// Full details of one home, in a panel on the left. A native modal <dialog> gives us Esc, focus
// trapping and focus return.
export default function HouseDetails({ result, mode, constraints, onClose }) {
  const ref = useRef(null)

  useLayoutEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    const { overflow } = document.body.style
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = overflow
      dialog.close()
    }
  }, [])

  const l = result.listing
  const ws = result.winter_score
  const short = mode === '1_month'
  const live = l.winter_live || {}
  const history = l.winter_historical || {}
  const aqi = getAqi(l, mode)
  const withUnit = (value, unit) => (value == null ? null : `${value} ${unit}`)
  const weather = short
    ? [
        [aqi?.label, aqi?.value],
        ['PM2.5 now', withUnit(live.current_pm25, 'µg/m³')],
        ['PM2.5, last 30 days', withUnit(live.past_30d_avg_pm25, 'µg/m³')],
        ['PM2.5, next 7 days', withUnit(live.forecast_7d_avg_pm25, 'µg/m³')],
        ['Foggy days, last 30', live.past_30d_fog_days],
        ['Foggy days, next 16', live.forecast_16d_fog_days],
        ['Rain in a winter', withUnit(history.avg_winter_rain_mm, 'mm')],
      ]
    : [
        [aqi?.label, aqi?.value],
        ['Average PM2.5', withUnit(history.avg_pm25, 'µg/m³')],
        ['Foggy days in a winter', history.fog_days_per_winter],
        ['Rain in a winter', withUnit(history.avg_winter_rain_mm, 'mm')],
      ]

  return (
    <dialog
      ref={ref}
      aria-label={`Details of ${l.title}`}
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose() // the dimmed page behind the panel
      }}
      className="house-details fixed inset-y-0 right-auto left-0 m-0 h-dvh max-h-none w-full max-w-md overflow-hidden bg-white p-0 text-slate-700 shadow-2xl backdrop:bg-slate-950/45"
    >
      <div className="h-full overflow-y-auto overscroll-contain">
        <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-slate-100 bg-white px-5 py-3">
          <Scores winter={ws.total} match={result.match_score} />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close details"
            className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-xl leading-none text-slate-700 hover:bg-slate-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-700"
          >
            ×
          </button>
        </div>

        <div className="px-5 py-4">
          <div className="text-2xl font-extrabold tracking-tight text-sky-950">{formatPrice(result.price_inr, mode)}</div>
          {short && l.monthly_rent_inr != null && (
            <p className="text-xs text-slate-500">
              Estimated 1-month price. The normal rent is {formatPrice(l.monthly_rent_inr, 'long_term')}.
            </p>
          )}
          <h2 className="mt-2 text-lg leading-snug font-bold text-slate-900">{l.title}</h2>
          <p className="text-sm text-slate-600">{l.locality}</p>
        </div>

        {result.tradeoff_summary && (
          <Section title="Why this home"><p className="text-sm leading-6">{result.tradeoff_summary}</p></Section>
        )}

        <Section title="The home">
          <Facts
            items={[
              ['Size', l.bhk == null ? null : formatBhk(l.bhk)],
              ['Area', l.area_sqft ? `${l.area_sqft.toLocaleString('en-IN')} sq ft` : null],
              ['Furnishing', formatFurnishing(l) ?? 'Not given'],
              ['Type', l.property_type],
            ]}
          />
        </Section>

        <Section title="Winter" note={`${formatWinterBasis(ws.basis)}. Higher scores are better.`}>
          <div className="space-y-1.5">
            <ScoreBar label="Air" value={ws.aqi} />
            <ScoreBar label="Fog" value={ws.fog} />
            <ScoreBar label="Rain" value={ws.rain} />
          </div>
          <div className="mt-4"><Facts items={weather} /></div>
        </Section>

        <Section title="Nearby" note="Straight-line distances.">
          <ul className="space-y-2.5 text-sm">
            {result.area_km != null && (
              <li className="flex gap-2">
                <PlaceIcon type="area" />
                <span><b className="font-semibold text-slate-900">{result.area_km} km</b> from {constraints.near_locality}</span>
              </li>
            )}
            {getPoiEntries(l).map((poi) => (
              <li key={poi.type} className="flex gap-2">
                <PlaceIcon type={poi.type} />
                <span>
                  <b className="font-semibold text-slate-900">{poi.distance} km</b> to {poi.name}
                  {poi.count > 0 && (
                    <span className="block text-xs text-slate-500">
                      {poi.count} {poi.type}{poi.count === 1 ? '' : 's'} within 2 km
                    </span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </Section>
      </div>
    </dialog>
  )
}
