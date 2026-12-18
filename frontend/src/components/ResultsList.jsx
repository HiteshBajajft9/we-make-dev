import ListingCard from './ListingCard'

export default function ResultsList({ results, notes, selectedId, onSelect, mode }) {
  return (
    <div className="space-y-3 sm:space-y-4">
      <div className="flex items-end justify-between gap-3 px-1 pb-1">
        <div>
          <div className="text-xs font-bold tracking-[0.14em] text-sky-800 uppercase">Your shortlist</div>
          <h2 className="mt-1 text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">Homes worth a closer look</h2>
        </div>
        <div className="shrink-0 rounded-xl border border-sky-100 bg-white/90 px-3 py-2 text-right shadow-sm">
          <span className="block text-lg leading-5 font-bold tabular-nums text-sky-950">{results.length}</span>
          <span className="text-[10px] font-semibold tracking-wide text-slate-500 uppercase">matches</span>
        </div>
      </div>
      {notes?.map((n) => (
        <div key={n} className="rounded-xl border border-sky-100 bg-white/90 px-3 py-2.5 text-sm text-slate-600 shadow-sm">{n}</div>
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
