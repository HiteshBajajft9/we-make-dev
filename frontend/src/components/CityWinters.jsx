import { CITY_WINTER } from '../config'
import { ScoreBar, WinterDial } from './HouseParts'

// Real winter averages for each city we cover.
export default function CityWinters() {
  return (
    <section id="cities" className="mx-auto w-full max-w-5xl scroll-mt-6 px-4 sm:px-6">
      <div className="text-center">
        <h2 className="font-display text-3xl font-medium tracking-tight text-ink sm:text-5xl">What winter is like in each city</h2>
        <p className="mt-2 text-base text-ink/75">Average of our homes over the last 3 winters, November to February.</p>
      </div>
      <div className="mt-7 grid gap-5 min-[560px]:grid-cols-2">
        {CITY_WINTER.map((c) => (
          <article key={c.city} className="rounded-2xl border border-ink/12 bg-white p-5 shadow-[0_16px_40px_rgba(94,66,28,0.14)]">
            <div className="flex items-center justify-between gap-3">
              <h3 className="font-display text-3xl font-semibold text-ink">{c.city}</h3>
              <WinterDial value={c.score} size={76} />
            </div>
            <div className="mt-4 space-y-2">
              <ScoreBar label="Air" value={c.air} />
              <ScoreBar label="Fog" value={c.fog} />
              <ScoreBar label="Rain" value={c.rain} />
            </div>
            <dl className="mt-4 grid grid-cols-3 gap-2 border-t border-ink/12 pt-4 text-center">
              {[[c.aqi, 'AQI'], [c.fogDays, 'foggy days'], [`${c.rainMm} mm`, 'rain']].map(([value, label]) => (
                <div key={label} className="flex flex-col-reverse">
                  <dt className="text-xs text-ink/75">{label}</dt>
                  <dd className="text-lg font-bold text-ink tabular-nums">{value}</dd>
                </div>
              ))}
            </dl>
          </article>
        ))}
      </div>
    </section>
  )
}
