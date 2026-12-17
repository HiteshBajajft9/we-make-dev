import ListingCard from './ListingCard'

export default function ResultsList({ results, notes, selectedId, onSelect, mode }) {
  return (
    <div className="space-y-3">
      {notes?.map((n) => (
        <div key={n} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-600">{n}</div>
      ))}
      {results.map((r, i) => (
        <ListingCard
          key={r.listing.listing_id}
          result={r}
          rank={i + 1}
          mode={mode}
          selected={selectedId === r.listing.listing_id}
          onSelect={() => onSelect(r.listing.listing_id)}
        />
      ))}
    </div>
  )
}
