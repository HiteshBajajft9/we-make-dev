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
      className="space-y-4"
    >
      <ModeToggle value={form.stay_type} onChange={(stay_type) => set({ stay_type })} />
      <CityPicker value={form.city} onChange={(city) => set({ city })} />

      {BOXES.map((b) => (
        <label key={b.key} className="block">
          <span className="text-sm font-medium text-slate-700">{b.label}</span>
          <textarea
            rows={2}
            value={form[b.key]}
            placeholder={b.placeholder}
            onChange={(e) => set({ [b.key]: e.target.value })}
            className="mt-1 w-full resize-none rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-sky-500 focus:ring-2 focus:ring-sky-200 focus:outline-none"
          />
        </label>
      ))}

      <div>
        <div className="mb-1.5 text-xs font-medium tracking-wide text-slate-500 uppercase">Try an example</div>
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((ex) => (
            <button
              key={ex.label}
              type="button"
              onClick={() => onChange(ex.value)}
              className="rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-medium text-sky-800 hover:bg-sky-100"
            >
              {ex.label}
            </button>
          ))}
        </div>
      </div>

      <button
        type="submit"
        disabled={loading}
        className="w-full rounded-lg bg-sky-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-sky-800 disabled:opacity-60"
      >
        {loading ? 'Thinking…' : 'Find winter-ready flats'}
      </button>
    </form>
  )
}
