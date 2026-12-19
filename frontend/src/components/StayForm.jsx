import CityPicker from './CityPicker'
import ModeToggle from './ModeToggle'

const EXAMPLES = [
  {
    label: 'Asthmatic intern, Gurgaon',
    value: { stay_type: '1_month', city: 'Gurgaon', about: 'Winter intern near DLF Phase 3, asthmatic',
      strict: 'Under ₹20k, hospital nearby', flexible: 'Less fog, quieter area' },
  },
  {
    label: 'Family moving to Mumbai',
    value: { stay_type: 'long_term', city: 'Mumbai', about: 'Family with a toddler, working near Andheri',
      strict: '2BHK, under ₹35k, hospital within 2 km', flexible: 'Clean air, less rain' },
  },
  {
    label: 'Buy in Gurgaon',
    value: { stay_type: 'buy', city: 'Gurgaon', about: 'Buying a home near a metro station',
      strict: '2BHK, budget 1 crore', flexible: 'Near a park, less fog' },
  },
]

const BOXES = [
  { key: 'about', label: 'About your stay', placeholder: 'e.g. Winter intern near Cyber City, asthmatic' },
  { key: 'strict', label: 'Strict (must-haves)', placeholder: 'e.g. Under ₹20k, hospital nearby' },
  { key: 'flexible', label: 'Flexible (nice-to-haves)', placeholder: 'e.g. Less fog, quieter area' },
]

export default function StayForm({ form, onChange, onSubmit, loading }) {
  const set = (patch) => onChange({ ...form, ...patch })

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        onSubmit()
      }}
      className="grid gap-2 rounded-[26px] border border-white/90 bg-white/95 p-3 shadow-[0_24px_65px_rgba(7,42,66,0.2)] backdrop-blur-xl sm:gap-2.5 sm:p-4 md:grid-cols-2"
    >
      <div className="col-span-full flex items-start justify-between gap-3">
        <div>
          <div className="text-base font-bold tracking-tight text-slate-900">Build your search</div>
          <div className="mt-0.5 text-xs text-slate-500">A few details help us find a better fit.</div>
        </div>
        <span className="rounded-full bg-cyan-50 px-2.5 py-1 text-[10px] font-bold tracking-wide text-cyan-800 uppercase">Winter edit</span>
      </div>
      <div className="col-span-full grid gap-2 md:grid-cols-[minmax(0,1fr)_minmax(180px,0.7fr)] md:items-end">
        <ModeToggle value={form.stay_type} onChange={(stay_type) => set({ stay_type })} />
        <CityPicker value={form.city} onChange={(city) => set({ city })} />
      </div>

      {BOXES.map((b) => (
        <label key={b.key} className={`block ${b.key === 'about' ? 'col-span-full' : 'md:col-span-1'}`}>
          <span className="text-sm font-medium text-slate-700">{b.label}</span>
          <textarea
            rows={2}
            value={form[b.key]}
            placeholder={b.placeholder}
            onChange={(e) => set({ [b.key]: e.target.value })}
            className="mt-1 w-full resize-none rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-1.5 text-sm leading-5 text-slate-800 placeholder:text-slate-400 hover:border-sky-300 focus:border-cyan-500 focus:bg-white focus:ring-4 focus:ring-cyan-100 focus:outline-none lg:h-12"
          />
        </label>
      ))}

      <div className="col-span-full">
        <div className="mb-1 text-xs font-medium tracking-wide text-slate-500 uppercase">Try an example</div>
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((ex) => (
            <button
              key={ex.label}
              type="button"
              onClick={() => onChange(ex.value)}
              className="rounded-full border border-sky-200 bg-sky-50 px-2.5 py-1 text-[11px] font-medium text-sky-800 shadow-sm hover:-translate-y-0.5 hover:border-sky-300 hover:bg-sky-100 hover:shadow-md"
            >
              {ex.label}
            </button>
          ))}
        </div>
      </div>

      <button
        type="submit"
        disabled={loading}
        aria-busy={loading}
        className="col-span-full w-full rounded-xl bg-[linear-gradient(135deg,#075985,#0e7490)] px-4 py-2.5 text-sm font-semibold text-white shadow-[0_10px_24px_rgba(14,116,144,0.25)] hover:-translate-y-0.5 hover:shadow-[0_14px_28px_rgba(14,116,144,0.32)] active:translate-y-0 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {loading ? (
          <span role="status" aria-live="polite" className="inline-flex items-center justify-center gap-2">
            <svg
              aria-hidden="true"
              className="h-4 w-4 animate-spin motion-reduce:animate-none"
              viewBox="0 0 24 24"
              fill="none"
            >
              <circle cx="12" cy="12" r="10" stroke="currentColor" strokeOpacity="0.25" strokeWidth="4" />
              <path d="M4 12a8 8 0 0 1 8-8" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
            </svg>
            Thinking…
          </span>
        ) : 'Find winter-ready flats'}
      </button>
    </form>
  )
}
