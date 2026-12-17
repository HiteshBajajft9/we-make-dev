import { MODES } from '../config'

export default function ModeToggle({ value, onChange }) {
  return (
    <div className="grid grid-cols-2 gap-1 rounded-xl bg-slate-200/70 p-1" role="radiogroup" aria-label="Stay type">
      {MODES.map((m) => {
        const active = value === m.id
        return (
          <button
            key={m.id}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(m.id)}
            className={`rounded-lg px-3 py-2 text-left transition ${
              active ? 'bg-white shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <div className="text-sm font-semibold">{m.label}</div>
            <div className="text-xs text-slate-500">{m.hint}</div>
          </button>
        )
      })}
    </div>
  )
}
