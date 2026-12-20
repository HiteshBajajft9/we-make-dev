import { useLayoutEffect, useRef } from 'react'
import { CITIES } from '../config'
import Choice from './Choice'

// Stay types worded to fit the sentence "I'm looking for …".
const STAYS = [
  { id: '1_month', label: 'a 1-month winter stay', hint: 'Scored on the live forecast' },
  { id: 'long_term', label: 'a long-term rental', hint: 'Scored on the last 3 winters' },
  { id: 'buy', label: 'a home to buy', hint: 'Scored on the last 3 winters' },
]

const LINES = [
  { key: 'about', start: 'I’d love', hint: 'Better fits get a higher match.', placeholder: 'less fog, a metro nearby…' },
  { key: 'strict', start: 'It must have', hint: 'Homes that don’t fit are left out.', placeholder: '2BHK, under ₹30k…' },
]

function WritingLine({ start, hint, placeholder, value, onChange }) {
  const ref = useRef(null)

  // Grow with the text, so a long answer stays readable.
  useLayoutEffect(() => {
    ref.current.style.height = 'auto'
    ref.current.style.height = `${ref.current.scrollHeight + 2}px`
  }, [value])

  return (
    <label className="block sm:flex sm:items-baseline sm:gap-4">
      <span className="shrink-0 sm:w-40">{start}</span>
      <span className="block min-w-0 flex-1">
        <textarea
          ref={ref}
          rows={1}
          value={value}
          placeholder={placeholder}
          onChange={(e) => onChange(e.target.value)}
          className="block w-full resize-none overflow-hidden border-b-2 border-ink/25 bg-transparent py-0.5 text-brick placeholder:text-ink/50 placeholder:italic hover:border-ink/45 focus:border-brick focus:outline-none"
        />
        <span className="mt-1.5 block font-sans text-sm leading-5 text-ink/75">{hint}</span>
      </span>
    </label>
  )
}

export default function StayForm({ form, onChange, onSubmit, loading }) {
  const set = (patch) => onChange({ ...form, ...patch })

  return (
    <form
      aria-label="Search for a home"
      onSubmit={(e) => {
        e.preventDefault()
        onSubmit()
      }}
      className="mx-auto max-w-3xl rounded-[28px] border border-ink/15 bg-[#fffaf0] px-6 py-8 font-display text-[21px] leading-[1.5] text-ink shadow-[0_24px_60px_rgba(94,66,28,0.18)] sm:px-12 sm:py-12 sm:text-[25px]"
    >
      <h2 className="text-3xl font-medium tracking-tight italic sm:text-[40px]">Dear winter,</h2>
      <p className="mt-5 leading-[1.75]">
        I’m looking for <Choice label="Looking for" value={form.stay_type} options={STAYS} onChange={(stay_type) => set({ stay_type })} />{' '}
        in <Choice label="City" value={form.city} options={CITIES} onChange={(city) => set({ city })} />
      </p>
      <div className="mt-6 space-y-6">
        {LINES.map(({ key, ...line }) => (
          <WritingLine key={key} {...line} value={form[key]} onChange={(value) => set({ [key]: value })} />
        ))}
      </div>

      <div className="mt-9 flex flex-col gap-3 font-sans sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-ink/75">Leave the lines empty to see every home.</p>
        <button
          type="submit"
          disabled={loading}
          aria-busy={loading}
          className="inline-flex items-center justify-center gap-2 rounded-full bg-ink px-8 py-3.5 text-base font-semibold text-white shadow-[0_12px_30px_rgba(31,42,68,0.25)] hover:-translate-y-0.5 hover:bg-brick focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading && (
            <svg aria-hidden="true" className="h-4 w-4 animate-spin" viewBox="0 0 24 24" fill="none">
              <circle cx="12" cy="12" r="10" stroke="currentColor" strokeOpacity="0.25" strokeWidth="4" />
              <path d="M4 12a8 8 0 0 1 8-8" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
            </svg>
          )}
          {loading ? 'Finding homes…' : <>Find my home <span aria-hidden="true">→</span></>}
        </button>
      </div>
    </form>
  )
}
