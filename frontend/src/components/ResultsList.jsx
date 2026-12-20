import ListingCard from './ListingCard'

export const SORTS = {
  winter: { label: 'Winter score', value: (r) => [r.winter_score.total, r.match_score] },
  match: { label: 'Match %', value: (r) => [r.match_score, r.winter_score.total] },
}

export function sortResults(results, sort) {
  const value = SORTS[sort].value
  return [...results].sort((a, b) => value(b)[0] - value(a)[0] || value(b)[1] - value(a)[1])
}

export default function ResultsList({ results, notes, constraints, sort, onSort, selectedId, onOpen, mode }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-3 px-1">
        <h2 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
          {results.length} {results.length === 1 ? 'home' : 'homes'}
        </h2>
        {results.length > 0 && (
          <label className="flex items-center gap-2 text-sm text-slate-600">
            Sort by
            <select
              value={sort}
              onChange={(e) => onSort(e.target.value)}
              className="cursor-pointer rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 font-semibold text-slate-800 shadow-sm hover:border-sky-300 focus:border-cyan-500 focus:ring-4 focus:ring-cyan-100 focus:outline-none"
            >
              {Object.entries(SORTS).map(([key, { label }]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </label>
        )}
      </div>
      {notes?.map((n) => (
        <div key={n} className="rounded-xl border border-sky-100 bg-white/90 px-3 py-2.5 text-sm text-slate-600 shadow-sm">{n}</div>
      ))}
      <div className="grid gap-3 min-[560px]:grid-cols-2">
        {results.map((r, i) => (
          <ListingCard
            key={r.listing.listing_id}
            result={r}
            rank={i + 1}
            mode={mode}
            constraints={constraints}
            selected={selectedId === r.listing.listing_id}
            onOpen={() => onOpen(r.listing.listing_id)}
          />
        ))}
      </div>
    </div>
  )
}
