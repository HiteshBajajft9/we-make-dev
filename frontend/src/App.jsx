import { useState } from 'react'
import { searchFlats } from './api/client'
import ClarificationCard from './components/ClarificationCard'
import MapView from './components/MapView'
import ResultsList from './components/ResultsList'
import StayForm from './components/StayForm'
import { CITIES, USE_MOCK_API } from './config'

const EMPTY_FORM = { stay_type: '1_month', city: 'Gurgaon', about: '', strict: '', flexible: '' }

export default function App() {
  const [form, setForm] = useState(EMPTY_FORM)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [response, setResponse] = useState(null) // last API response (CLARIFY or READY)
  const [searchedMode, setSearchedMode] = useState(form.stay_type)
  const [selectedId, setSelectedId] = useState(null)

  async function run(extra = {}) {
    setLoading(true)
    setError(null)
    try {
      const res = await searchFlats({ ...form, clarification_answers: null, use_smart_defaults: false, ...extra })
      setResponse(res)
      setSearchedMode(form.stay_type)
      setSelectedId(res.results?.[0]?.listing.listing_id ?? null)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const city = CITIES.find((c) => c.id === form.city) ?? CITIES[0]
  const results = response?.status === 'READY' ? response.results : []

  return (
    <div className="mx-auto flex min-h-screen max-w-7xl flex-col px-4 py-6">
      <header className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">❄️ Winter Flat Finder</h1>
          <p className="text-sm text-slate-600">Flats ranked by smog, fog and rain, not just rent.</p>
        </div>
        {USE_MOCK_API && (
          <span className="rounded-full bg-violet-100 px-3 py-1 text-xs font-semibold text-violet-800" title="VITE_USE_MOCK_API=true">
            Mock API
          </span>
        )}
      </header>

      <div className="grid flex-1 gap-6 lg:grid-cols-[360px_1fr]">
        <aside className="space-y-4">
          <StayForm form={form} onChange={setForm} onSubmit={() => run()} loading={loading} />
          {response?.status === 'CLARIFY' && (
            <ClarificationCard
              key={JSON.stringify(response.questions)}
              questions={response.questions}
              loading={loading}
              onAnswer={(answers) => run({ clarification_answers: answers })}
              onUseDefaults={() => run({ use_smart_defaults: true })}
            />
          )}
          {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">{error}</div>}
        </aside>

        <main className="grid gap-4 lg:h-[calc(100vh-8rem)] lg:grid-cols-2">
          <section className="order-2 overflow-y-auto pr-1 lg:order-1">
            {response?.status === 'READY' ? (
              <ResultsList
                results={results}
                notes={response.notes}
                selectedId={selectedId}
                onSelect={setSelectedId}
                mode={searchedMode}
              />
            ) : (
              <div className="flex h-full min-h-40 items-center justify-center rounded-xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">
                Describe your stay, or tap an example, to see ranked flats here.
              </div>
            )}
          </section>
          <section className="order-1 h-80 lg:order-2 lg:h-full">
            <MapView results={results} center={city.center} selectedId={selectedId} onSelect={setSelectedId} stayType={searchedMode} />
          </section>
        </main>
      </div>
    </div>
  )
}
