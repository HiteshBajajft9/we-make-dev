import ListingCard from './ListingCard'

export const SORTS = {
  winter: { label: 'Winter score', ribbon: 'Best for winter', value: (r) => [r.winter_score.total, r.match_score] },
  match: { label: 'Match %', ribbon: 'Best match', value: (r) => [r.match_score, r.winter_score.total] },
}

export function sortResults(results, sort) {
  const value = SORTS[sort].value
  return [...results].sort((a, b) => value(b)[0] - value(a)[0] || value(b)[1] - value(a)[1])
}

export default function ResultsList({ results, notes, constraints, sort, onSort, selectedId, onOpen, mode }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-3 px-1">
        <h2 className="text-xl font-bold tracking-tight text-ink sm:text-2xl">
          {results.length} {results.length === 1 ? 'home' : 'homes'}
        </h2>
        {results.length > 0 && (
          <label className="flex items-center gap-2 text-sm text-ink/85">
            Sort by
            <select
              value={sort}
              onChange={(e) => onSort(e.target.value)}
              className="cursor-pointer rounded-xl border border-ink/12 bg-white px-2.5 py-1.5 font-semibold text-ink hover:border-ink/35 focus:border-brick focus:ring-4 focus:ring-brick/15 focus:outline-none"
            >
              {Object.entries(SORTS).map(([key, { label }]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </label>
        )}
      </div>
      {notes?.map((n) => (
        <div key={n} className="rounded-xl border border-ink/12 bg-white px-3 py-2.5 text-sm text-ink/85">{n}</div>
      ))}
      <div className="grid gap-3 min-[560px]:grid-cols-2">
        {results.map((r, i) => (
          <ListingCard
            key={r.listing.listing_id}
            result={r}
            rank={i + 1}
            ribbon={i === 0 && results.length > 1 ? SORTS[sort].ribbon : null}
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
