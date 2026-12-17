import { CITIES } from '../config'

export default function CityPicker({ value, onChange }) {
  return (
    <label className="block">
      <span className="text-sm font-medium text-slate-700">City</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-sky-500 focus:ring-2 focus:ring-sky-200 focus:outline-none"
      >
        {CITIES.map((c) => (
          <option key={c.id} value={c.id}>{c.label}</option>
        ))}
      </select>
    </label>
  )
}
