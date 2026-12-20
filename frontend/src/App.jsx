import { useEffect, useMemo, useRef, useState } from 'react'
import { searchFlats } from './api/client'
import CityWinters from './components/CityWinters'
import Footer from './components/Footer'
import Hero from './components/Hero'
import HouseDetails from './components/HouseDetails'
import LoadingHomes from './components/LoadingHomes'
import MapView from './components/MapView'
import ResultsList, { sortResults } from './components/ResultsList'
import StayForm from './components/StayForm'
import { CITIES, USE_MOCK_API } from './config'

const EMPTY_FORM = { stay_type: '1_month', city: 'Gurgaon', about: '', strict: '' }

function isRecord(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function validateSearchResponse(res) {
  if (!isRecord(res)) throw new Error('Search returned an invalid response.')

  if (res.status === 'READY') {
    const validNotes = res.notes == null ||
      (Array.isArray(res.notes) && res.notes.every((note) => typeof note === 'string'))
    const validResults = Array.isArray(res.results) && res.results.every((result) =>
      isRecord(result) &&
      isRecord(result.listing) &&
      typeof result.listing.listing_id === 'string' &&
      result.listing.listing_id.trim() !== '',
    )
    if (!validNotes || !validResults) throw new Error('Search returned malformed results.')
    return
  }

  throw new Error('Search returned an unexpected response status.')
}

export default function App() {
  const [form, setForm] = useState(EMPTY_FORM)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [response, setResponse] = useState(null) // last API response
  const [searchedMode, setSearchedMode] = useState(form.stay_type)
  const [selectedId, setSelectedId] = useState(null) // highlighted on the list and map
  const [openId, setOpenId] = useState(null) // shown in the details panel
  const [sort, setSort] = useState('winter')
  const resultsRef = useRef(null)

  // The results open below the search box, so bring them into view as soon as a search starts.
  useEffect(() => {
    if (loading) resultsRef.current?.scrollIntoView({ block: 'start' })
  }, [loading])

  async function run() {
    setLoading(true)
    setError(null)
    try {
      const res = await searchFlats(form)
      validateSearchResponse(res)
      setResponse(res)
      setSearchedMode(form.stay_type)
      setSelectedId(null)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const city = CITIES.find((c) => c.id === form.city) ?? CITIES[0]
  const results = useMemo(() => sortResults(response?.results ?? [], sort), [response, sort])
  const openResult = results.find((r) => r.listing.listing_id === openId)

  function openHouse(id) {
    setSelectedId(id)
    setOpenId(id)
  }

  const ready = response?.status === 'READY'

  return (
    <div id="top">
      <Hero />
      <section id="search" className="relative z-10 -mt-24 scroll-mt-4 px-4 pb-16 sm:px-6 lg:-mt-32">
        <StayForm form={form} onChange={setForm} onSubmit={run} loading={loading} />
        {USE_MOCK_API && <p className="mt-3 text-center text-xs text-ink/75">Using sample data (VITE_USE_MOCK_API=true)</p>}
      </section>

      {(loading || error || ready) && (
        <main
          ref={resultsRef}
          className="mx-auto mb-20 grid max-w-7xl scroll-mt-4 gap-4 px-4 sm:px-6 lg:h-[calc(100vh-2rem)] lg:min-h-[560px] lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)] lg:gap-5 lg:px-8"
        >
          <section className="min-w-0 lg:min-h-0 lg:overflow-y-auto lg:pr-1">
            {loading ? <LoadingHomes /> : error ? (
              <div role="alert" className="rounded-xl border border-brick/40 bg-white px-4 py-3 text-sm text-brick">{error}</div>
            ) : (
              <ResultsList
                results={results}
                notes={response.notes}
                constraints={response.constraints}
                sort={sort}
                onSort={setSort}
                selectedId={selectedId}
                onOpen={openHouse}
                mode={searchedMode}
              />
            )}
          </section>
          <section className="h-80 min-w-0 overflow-hidden rounded-2xl border border-ink/12 bg-white p-1.5 shadow-[0_14px_36px_rgba(94,66,28,0.14)] lg:h-full">
            <div className="isolate h-full overflow-hidden rounded-[14px]">
              <MapView results={results} center={city.center} selectedId={selectedId} onSelect={openHouse} />
            </div>
          </section>
        </main>
      )}

      <CityWinters />
      <Footer />

      {openResult && (
        <HouseDetails
          key={openId}
          result={openResult}
          mode={searchedMode}
          constraints={response.constraints}
          onClose={() => setOpenId(null)}
        />
      )}
    </div>
  )
}
