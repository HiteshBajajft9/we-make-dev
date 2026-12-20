import { useId, useRef, useState } from 'react'

// A dropdown that reads as part of a sentence. Follows the WAI-ARIA "select-only combobox" pattern.
export default function Choice({ label, value, options, onChange }) {
  const id = useId()
  const button = useRef(null)
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const current = Math.max(0, options.findIndex((option) => option.id === value))

  function show() {
    setActive(current)
    setOpen(true)
  }

  function pick(index) {
    onChange(options[index].id)
    setOpen(false)
  }

  function onKeyDown(e) {
    const last = options.length - 1
    const moves = { ArrowDown: Math.min(active + 1, last), ArrowUp: Math.max(active - 1, 0), Home: 0, End: last }
    if (e.key in moves) {
      e.preventDefault()
      if (open) setActive(moves[e.key])
      else show()
    } else if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      if (open) pick(active)
      else show()
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <span className="relative inline-block">
      <button
        ref={button}
        type="button"
        role="combobox"
        aria-label={label}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-activedescendant={open ? `${id}-${active}` : undefined}
        onClick={() => {
          button.current.focus() // Safari doesn't focus buttons on click
          if (open) setOpen(false)
          else show()
        }}
        onKeyDown={onKeyDown}
        onBlur={() => setOpen(false)}
        className={`inline-flex cursor-pointer items-center gap-2 rounded-t-md border-b-2 px-1 leading-[1.5] text-brick hover:border-brick hover:bg-brick/[0.06] focus-visible:border-brick focus-visible:bg-brick/[0.08] focus-visible:outline-none ${
          open ? 'border-brick bg-brick/[0.08]' : 'border-brick/45'
        }`}
      >
        {options[current].label}
        <svg aria-hidden="true" viewBox="0 0 12 8" className={`h-2.5 w-3.5 transition-transform ${open ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
          <path d="m1 1.5 5 5 5-5" />
        </svg>
      </button>
      {open && (
        <ul
          id={`${id}-list`}
          role="listbox"
          aria-label={label}
          className="choice-menu absolute top-full left-0 z-20 mt-2 w-max min-w-full rounded-2xl border border-ink/15 bg-white p-1.5 text-lg leading-snug shadow-[0_18px_44px_rgba(94,66,28,0.24)]"
        >
          {options.map((option, i) => (
            <li
              key={option.id}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === current}
              onMouseDown={(e) => e.preventDefault()} // keep focus on the button, so it doesn't close first
              onMouseEnter={() => setActive(i)}
              onClick={() => pick(i)}
              className={`flex cursor-pointer items-center justify-between gap-6 rounded-xl px-3.5 py-2.5 ${i === active ? 'bg-paper' : ''} ${i === current ? 'text-brick' : 'text-ink'}`}
            >
              <span>
                {option.label}
                {option.hint && <span className="block font-sans text-[13px] leading-5 text-ink/75">{option.hint}</span>}
              </span>
              <svg aria-hidden="true" viewBox="0 0 16 12" className={`h-3 w-4 shrink-0 ${i === current ? '' : 'invisible'}`} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <path d="m1.5 6.5 4 4 9-9" />
              </svg>
            </li>
          ))}
        </ul>
      )}
    </span>
  )
}
