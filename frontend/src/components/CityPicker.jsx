import { CITIES } from '../config'

export default function CityPicker({ value, onChange }) {
  return (
    <label className="block">
      <span className="text-xs font-bold tracking-wide text-slate-700 uppercase">Choose a city</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full cursor-pointer rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2 text-sm font-semibold text-slate-800 shadow-sm hover:border-sky-300 hover:bg-white focus:border-cyan-500 focus:bg-white focus:ring-4 focus:ring-cyan-100 focus:outline-none"
      >
        {CITIES.map((c) => (
          <option key={c.id} value={c.id}>{c.label}</option>
        ))}
      </select>
    </label>
  )
}
