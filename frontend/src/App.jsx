import { useEffect, useRef, useState } from 'react'
import { searchFlats } from './api/client'
import ClarificationCard from './components/ClarificationCard'
import WinterBackdrop from './components/WinterBackdrop'
import MapView from './components/MapView'
import ResultsList from './components/ResultsList'
import StayForm from './components/StayForm'
import { CITIES, USE_MOCK_API } from './config'

const EMPTY_FORM = { stay_type: '1_month', city: 'Gurgaon', about: '', strict: '', flexible: '' }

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

  if (res.status === 'CLARIFY') {
    const validQuestions = Array.isArray(res.questions) && res.questions.every((question) =>
      isRecord(question) &&
      typeof question.id === 'string' &&
      typeof question.question === 'string' &&
      (question.suggested_default == null || typeof question.suggested_default === 'string'),
    )
    if (!validQuestions) throw new Error('Search returned malformed clarification questions.')
    return
  }

  throw new Error('Search returned an unexpected response status.')
}

export default function App() {
  const [form, setForm] = useState(EMPTY_FORM)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [response, setResponse] = useState(null) // last API response (CLARIFY or READY)
  const [clarificationAnswers, setClarificationAnswers] = useState({})
  const [searchedMode, setSearchedMode] = useState(form.stay_type)
  const [selectedId, setSelectedId] = useState(null)
  const clarificationRef = useRef(null)
  const resultsRef = useRef(null)

  useEffect(() => {
    if (response?.status !== 'CLARIFY') return
    const behavior = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'
    clarificationRef.current?.scrollIntoView({ behavior, block: 'center' })
  }, [response?.status])

  // Below lg the results sit under the form, so bring them into view after every search.
  useEffect(() => {
    if (response?.status !== 'READY' || window.matchMedia('(min-width: 1024px)').matches) return
    const behavior = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'
    resultsRef.current?.scrollIntoView({ behavior, block: 'start' })
  }, [response])

  async function run(extra = {}, isClarificationContinuation = false) {
    if (!isClarificationContinuation) setClarificationAnswers({})
    setLoading(true)
    setError(null)
    try {
      const res = await searchFlats({ ...form, clarification_answers: null, use_smart_defaults: false, ...extra })
      validateSearchResponse(res)
      setResponse(res)
      if (res.status === 'READY') setClarificationAnswers({})
      setSearchedMode(form.stay_type)
      setSelectedId(res.results?.[0]?.listing?.listing_id ?? null)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const city = CITIES.find((c) => c.id === form.city) ?? CITIES[0]
  const results = response?.status === 'READY' ? response.results : []

  return (
    <div className="page-enter relative isolate min-h-screen overflow-hidden">
      <div className="pointer-events-none absolute inset-x-0 top-0 z-0 h-[760px] overflow-hidden bg-[linear-gradient(135deg,#071b33_0%,#0c3151_48%,#125778_100%)] lg:h-[620px]">
        <div className="hero-glow absolute -top-28 right-[-6rem] h-80 w-80 rounded-full bg-cyan-300/25 blur-3xl" />
        <div className="hero-glow absolute top-32 left-[38%] h-52 w-52 rounded-full bg-sky-400/15 blur-3xl [animation-delay:-6s]" />
      </div>
      <WinterBackdrop />

      <div className="relative z-10 mx-auto flex min-h-screen max-w-7xl flex-col px-4 py-5 sm:px-6 lg:px-8 lg:py-7">
        <header className="mb-4 flex items-center justify-between sm:mb-5">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-white/15 bg-white/10 text-xl text-cyan-100 shadow-lg shadow-sky-950/20 backdrop-blur">❄</div>
            <div>
              <div className="mb-1 flex items-center gap-2 text-[10px] font-bold tracking-[0.2em] text-cyan-200 uppercase sm:text-xs">
                <span className="h-px w-5 bg-cyan-300/70" />
                Winter-ready living
              </div>
              <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">Winter Flat Finder</h1>
              <p className="mt-0.5 text-xs text-sky-100/75 sm:text-sm">Flats ranked by smog, fog and rain, not just rent.</p>
            </div>
          </div>
          {USE_MOCK_API && (
            <span className="hidden rounded-full border border-cyan-200/20 bg-white/10 px-3 py-1.5 text-xs font-semibold text-cyan-100 shadow-sm backdrop-blur sm:inline" title="VITE_USE_MOCK_API=true">
              Mock API
            </span>
          )}
        </header>

        <section className="mb-6 grid items-start gap-6 sm:mb-8 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] xl:gap-10">
          <div className="max-w-3xl">
            <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-cyan-100/15 bg-white/[0.07] px-3 py-1 text-[11px] font-medium text-cyan-100/90 backdrop-blur">
              <span className="h-1.5 w-1.5 rounded-full bg-teal-300 shadow-[0_0_10px_rgba(94,234,212,0.8)]" />
              Gurgaon &amp; Mumbai · Rent or buy
            </div>
            <h2 className="text-3xl leading-[1.08] font-bold tracking-[-0.035em] text-white sm:text-4xl lg:text-[48px]">
              Find a winter-ready home
              <span className="block bg-gradient-to-r from-cyan-200 to-teal-200 bg-clip-text text-transparent">with fewer compromises.</span>
            </h2>
            <p className="mt-3 max-w-xl text-sm leading-6 text-sky-100/80 sm:text-base">
              Compare homes through the season’s air, fog and rainfall—then choose the place that fits your life.
            </p>
            <div className="mt-5 hidden gap-2 xl:flex">
              <div className="rounded-2xl border border-white/10 bg-white/[0.07] px-4 py-3 text-white/90 shadow-lg shadow-sky-950/10 backdrop-blur">
                <div className="text-[10px] font-semibold tracking-[0.14em] text-cyan-200 uppercase">Climate-aware</div>
                <div className="mt-1 text-sm font-medium">Winter livability</div>
              </div>
              <div className="rounded-2xl border border-white/10 bg-white/[0.07] px-4 py-3 text-white/90 shadow-lg shadow-sky-950/10 backdrop-blur">
                <div className="text-[10px] font-semibold tracking-[0.14em] text-cyan-200 uppercase">Explore</div>
                <div className="mt-1 text-sm font-medium">Gurgaon · Mumbai</div>
              </div>
            </div>
          </div>
          <div className="min-w-0 space-y-3">
            <StayForm
              form={form}
              onChange={setForm}
              onSubmit={() => run()}
              loading={loading}
            />
            {response?.status === 'CLARIFY' && (
              <div ref={clarificationRef} className="scroll-mt-5">
                <ClarificationCard
                  key={JSON.stringify(response.questions)}
                  questions={response.questions}
                  answers={clarificationAnswers}
                  loading={loading}
                  onAnswer={(answers) => {
                    setClarificationAnswers(answers)
                    run({ clarification_answers: answers }, true)
                  }}
                  onAnswerChange={(questionId, value) => {
                    setClarificationAnswers((previous) => ({ ...previous, [questionId]: value }))
                  }}
                  onUseDefaults={() => run({ use_smart_defaults: true }, true)}
                />
              </div>
            )}
            {error && <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800 shadow-sm">{error}</div>}
          </div>
        </section>

        <main className="grid min-w-0 content-start gap-4 lg:h-[calc(100vh-22rem)] lg:min-h-[560px] lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)] lg:gap-5">
          <section ref={resultsRef} className="order-1 scroll-mt-4 min-h-0 min-w-0 max-h-none overflow-visible rounded-2xl pr-1 lg:order-1 lg:h-full lg:max-h-none lg:overflow-y-auto">
            {response?.status === 'READY' ? (
              <ResultsList
                results={results}
                notes={response.notes}
                selectedId={selectedId}
                onSelect={setSelectedId}
                mode={searchedMode}
              />
            ) : (
              <div className="flex h-full min-h-40 items-center justify-center rounded-2xl border border-dashed border-sky-200/80 bg-white/55 p-6 text-center text-sm text-slate-500 shadow-sm backdrop-blur">
                <div>
                  <div className="mx-auto mb-2 flex h-9 w-9 items-center justify-center rounded-full bg-sky-100 text-sky-700">❄</div>
                  Describe your stay, or tap an example, to see ranked flats here.
                </div>
              </div>
            )}
          </section>
          <section className="order-2 h-80 min-w-0 overflow-hidden rounded-2xl border border-white/80 bg-white/90 p-1.5 shadow-[0_20px_55px_rgba(15,56,78,0.18)] ring-1 ring-sky-900/5 backdrop-blur lg:order-2 lg:h-full lg:min-h-[560px]">
            <div className="h-full overflow-hidden rounded-[14px]">
              <MapView results={results} center={city.center} selectedId={selectedId} onSelect={setSelectedId} stayType={searchedMode} />
            </div>
          </section>
        </main>
      </div>
    </div>
  )
}
