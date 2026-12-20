// Small pieces shared by the house card and the details panel.
import { scoreTone } from '../lib/format'

const ICONS = {
  hospital: ['M5 21V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16M3 21h18', 'M12 6v6m-3-3h6M9 16h.01M15 16h.01'],
  station: ['M7 3h10a3 3 0 0 1 3 3v8a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V6a3 3 0 0 1 3-3Z', 'M4 12h16M8 21l4-3 4 3M8 8h.01M16 8h.01'],
  park: ['m12 3 6 8h-4l4 5h-5v5h-2v-5H6l4-5H6l6-8Z'],
  area: ['M12 21s7-6.2 7-11.5A7 7 0 0 0 5 9.5C5 14.8 12 21 12 21Z', 'M12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z'],
}

export function PlaceIcon({ type }) {
  return (
    <svg
      aria-hidden="true"
      className="h-4 w-4 shrink-0 text-brick"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {ICONS[type].map((d) => <path key={d} d={d} />)}
    </svg>
  )
}

export function ScoreBar({ label, value }) {
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-8 text-ink/75">{label}</span>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-ink/[0.07]">
        <div className="score-bar-fill h-1.5 rounded-full" style={{ width: `${value}%`, background: scoreTone(value).hex }} />
      </div>
      <span className="w-6 text-right tabular-nums text-ink/85">{value}</span>
    </div>
  )
}

export function WinterDial({ value, size = 56 }) {
  const length = 2 * Math.PI * 24
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg aria-hidden="true" viewBox="0 0 56 56" className="h-full w-full -rotate-90">
        <circle cx="28" cy="28" r="24" fill="none" stroke="rgba(31,42,68,0.1)" strokeWidth="5" />
        <circle
          className="dial-fill"
          cx="28"
          cy="28"
          r="24"
          fill="none"
          stroke={scoreTone(value).hex}
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={`${(value / 100) * length} ${length}`}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-ink">
        <span className="text-lg leading-none font-extrabold tabular-nums">{value}</span>
        <span className="mt-0.5 text-[9px] leading-none font-semibold text-ink/85">Winter</span>
      </div>
    </div>
  )
}

export function Scores({ winter, match }) {
  return (
    <div className="flex shrink-0 items-center gap-2.5">
      <div className="text-right">
        <div className="text-lg leading-none font-extrabold text-ink tabular-nums">{match}%</div>
        <div className="mt-0.5 text-[11px] font-semibold text-brick">Match</div>
      </div>
      <WinterDial value={winter} />
    </div>
  )
}
