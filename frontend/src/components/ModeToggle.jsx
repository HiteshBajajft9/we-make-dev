import { MODES } from '../config'

export default function ModeToggle({ value, onChange }) {
  return (
    <div className="grid grid-cols-3 gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/90 p-1.5" role="radiogroup" aria-label="Stay type">
      {MODES.map((m) => {
        const active = value === m.id
        return (
          <button
            key={m.id}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(m.id)}
            className={`min-h-[50px] min-w-0 rounded-xl px-1.5 py-1.5 text-center transition sm:px-2 ${
              active ? 'bg-white text-sky-950 shadow-[0_5px_16px_rgba(15,56,78,0.13)] ring-1 ring-sky-100' : 'text-slate-600 hover:bg-white/70 hover:text-slate-900'
            }`}
          >
            <div className="text-xs leading-4 font-bold sm:text-sm">{m.label}</div>
            <div className="mt-0.5 text-[10px] leading-3 text-slate-500 sm:text-[11px]">{m.hint}</div>
          </button>
        )
      })}
    </div>
  )
}
