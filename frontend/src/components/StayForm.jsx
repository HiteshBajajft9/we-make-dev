import { CITIES, MODES } from '../config'

const FIELD = 'mt-1 w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3 text-sm text-slate-800 shadow-sm ' +
  'hover:border-sky-300 focus:border-cyan-500 focus:bg-white focus:ring-4 focus:ring-cyan-100 focus:outline-none'

const BOXES = [
  {
    key: 'about',
    label: 'About your stay',
    hint: 'Homes that fit this better get a higher match. A budget, BHK or furnishing always counts as a must.',
    placeholder: 'e.g. I’m asthmatic and work near Cyber City. I’d like less fog and a metro nearby.',
    rows: 3,
  },
  {
    key: 'strict',
    label: 'Strict (must-haves)',
    hint: 'Homes that don’t fit these are left out.',
    placeholder: 'e.g. 2BHK, under ₹30k, hospital within 2 km',
    rows: 2,
  },
]

function Dropdown({ label, value, options, onChange }) {
  return (
    <label className="block min-w-0">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={`${FIELD} cursor-pointer py-2.5 font-semibold`}
      >
        {options.map((option) => <option key={option.id} value={option.id}>{option.label}</option>)}
      </select>
    </label>
  )
}

export default function StayForm({ form, onChange, onSubmit, loading }) {
  const set = (patch) => onChange({ ...form, ...patch })

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        onSubmit()
      }}
      className="grid gap-3.5 rounded-[26px] border border-white/90 bg-white/95 p-4 shadow-[0_24px_65px_rgba(7,42,66,0.2)] backdrop-blur-xl sm:p-5"
    >
      <div className="text-base font-bold tracking-tight text-slate-900">Build your search</div>
      <div className="grid gap-3 sm:grid-cols-2">
        <Dropdown label="City" value={form.city} options={CITIES} onChange={(city) => set({ city })} />
        <Dropdown label="Looking for" value={form.stay_type} options={MODES} onChange={(stay_type) => set({ stay_type })} />
      </div>

      {BOXES.map((box) => (
        <label key={box.key} className="block">
          <span className="text-sm font-medium text-slate-700">{box.label}</span>
          <textarea
            rows={box.rows}
            value={form[box.key]}
            placeholder={box.placeholder}
            onChange={(e) => set({ [box.key]: e.target.value })}
            className={`${FIELD} resize-none py-2 leading-5 placeholder:text-slate-400`}
          />
          <span className="mt-0.5 block text-xs text-slate-500">{box.hint}</span>
        </label>
      ))}

      <button
        type="submit"
        disabled={loading}
        aria-busy={loading}
        className="w-full rounded-xl bg-[linear-gradient(135deg,#075985,#0e7490)] px-4 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_rgba(14,116,144,0.25)] hover:-translate-y-0.5 hover:shadow-[0_14px_28px_rgba(14,116,144,0.32)] active:translate-y-0 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {loading ? (
          <span role="status" aria-live="polite" className="inline-flex items-center justify-center gap-2">
            <svg aria-hidden="true" className="h-4 w-4 animate-spin motion-reduce:animate-none" viewBox="0 0 24 24" fill="none">
              <circle cx="12" cy="12" r="10" stroke="currentColor" strokeOpacity="0.25" strokeWidth="4" />
              <path d="M4 12a8 8 0 0 1 8-8" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
            </svg>
            Finding homes…
          </span>
        ) : 'Find winter-ready flats'}
      </button>
    </form>
  )
}
