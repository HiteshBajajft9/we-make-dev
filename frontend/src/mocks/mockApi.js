// Fake POST /search used when VITE_USE_MOCK_API=true.
// Mirrors backend/src (rules parser + scoring) closely enough for UI work.
// The backend is the source of truth; keep response SHAPES in sync with API_CONTRACT.md.
import listings from './listings.json'

const DELAY_MS = 600
const SMART_DEFAULTS = { max_rent_inr: 25000, max_hospital_km: 3 }
const QUESTIONS = {
  max_rent_inr: { id: 'max_rent_inr', question: "What's your maximum monthly rent?", suggested_default: '₹25,000' },
  max_hospital_km: { id: 'max_hospital_km', question: 'How close should the nearest hospital be?', suggested_default: '3 km' },
}
const HEALTH = ['asthma', 'asthmatic', 'breath', 'lung', 'allerg', 'elderly', 'senior', 'infant', 'baby', 'pregnan', 'heart']

const clamp = (x) => Math.round(Math.max(0, Math.min(100, x)))

function extractRupees(text) {
  const t = text.toLowerCase()
  const patterns = [
    /(?:under|below|max|upto|up to|within|budget|less than|<)\s*(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*(k|lakh|lac)?\b/g,
    /(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)\s*(k|lakh|lac)?\b/g,
    /\b(\d+(?:\.\d+)?)\s*(k|lakh|lac)\b/g,
  ]
  for (const p of patterns) {
    for (const m of t.matchAll(p)) {
      let v = parseFloat(m[1].replace(/,/g, ''))
      if (m[2] === 'k') v *= 1000
      if (m[2] === 'lakh' || m[2] === 'lac') v *= 100000
      if (v >= 3000 && v <= 1000000) return Math.round(v)
    }
  }
  return null
}

const extractKm = (text) => {
  const m = String(text ?? '').toLowerCase().match(/(\d+(?:\.\d+)?)\s*(?:km|kms)?/)
  return m ? parseFloat(m[1]) : null
}

function parse(req) {
  const { about = '', strict = '', flexible = '' } = req
  const all = `${about} ${strict} ${flexible}`.toLowerCase()
  const s = strict.toLowerCase()
  const health = HEALTH.some((w) => all.includes(w))
  const w = health ? { aqi: 0.7, fog: 0.2, rain: 0.1 } : { aqi: 0.5, fog: 0.3, rain: 0.2 }
  if (/fog|visibility|commute|flight/.test(all)) w.fog += 0.1
  if (/rain|dry|damp/.test(all)) w.rain += 0.1
  const sum = w.aqi + w.fog + w.rain
  const weights = Object.fromEntries(Object.entries(w).map(([k, v]) => [k, +(v / sum).toFixed(2)]))

  const hospitalStrict = s.includes('hospital')
  const hospitalKm = hospitalStrict && /\d\s*km/.test(s) ? extractKm(s.match(/\d+(?:\.\d+)?\s*km/)[0]) : null
  const bhk = s.match(/(\d)\s*-?\s*bhk/)
  const near = about.match(/\bnear\s+([A-Za-z][A-Za-z0-9 .-]{2,40}?)(?=,|\.|;|$|\s+and\s|\s+with\s)/)

  const constraints = {
    max_rent_inr: extractRupees(strict) ?? extractRupees(about),
    min_bhk: bhk ? Number(bhk[1]) : null,
    furnished_required: s.includes('furnished') && !/(un|semi)[- ]?furnished/.test(s),
    max_hospital_km: hospitalKm,
    health_sensitive: health,
    near_locality: near ? near[1].trim() : null,
    weights,
  }
  const questions = []
  if (constraints.max_rent_inr == null) questions.push(QUESTIONS.max_rent_inr)
  if (hospitalStrict && hospitalKm == null) questions.push(QUESTIONS.max_hospital_km)
  return { constraints, questions, hospitalVague: hospitalStrict && hospitalKm == null }
}

function winterScore(l, mode, w) {
  const h = l.winter_historical
  const live = l.winter_live
  const short = mode === 'short_term'
  const pm25 = short ? live.forecast_14d_avg_pm25 ?? h.avg_pm25 : h.avg_pm25
  const fog = short ? clamp(100 * (1 - live.forecast_14d_fog_days / 10)) : clamp(100 * (1 - h.fog_days_per_winter / 40))
  const aqi = clamp(100 * (1 - (pm25 - 15) / 235))
  const rain = clamp(100 * (1 - h.avg_winter_rain_mm / 100))
  const total = clamp((aqi * w.aqi + fog * w.fog + rain * w.rain) / (w.aqi + w.fog + w.rain))
  return { total, aqi, fog, rain, basis: short ? 'live_14d' : 'historical_3yr' }
}

function airLabel(pm25) {
  if (pm25 <= 35) return 'good'
  if (pm25 <= 60) return 'moderate'
  if (pm25 <= 120) return 'poor'
  return 'very poor'
}

function summary(l, rent, mode) {
  const short = mode === 'short_term'
  const pm25 = short ? l.winter_live.forecast_14d_avg_pm25 : l.winter_historical.avg_pm25
  const fog = short ? l.winter_live.forecast_14d_fog_days : l.winter_historical.fog_days_per_winter
  return `[mock] ₹${rent.toLocaleString('en-IN')}/mo, ${l.nearest_hospital_km} km to ${l.nearest_hospital_name}; ` +
    `air is ${airLabel(pm25)} (PM2.5 ~${pm25}) with ~${fog} fog days ${short ? 'in the next 2 weeks' : 'per winter'}.`
}

export async function mockSearch(req) {
  await new Promise((r) => setTimeout(r, DELAY_MS))
  if (!['short_term', 'long_term'].includes(req.mode)) throw new Error('mode must be short_term or long_term')

  const { constraints, questions, hospitalVague } = parse(req)
  const answers = req.clarification_answers || {}
  const answered = Object.keys(answers).length > 0 || req.use_smart_defaults

  if (questions.length && !answered) return { status: 'CLARIFY', questions, constraints }

  if (constraints.max_rent_inr == null && (req.use_smart_defaults || answers.max_rent_inr)) {
    constraints.max_rent_inr = extractRupees(`budget ${answers.max_rent_inr ?? ''}`) ?? SMART_DEFAULTS.max_rent_inr
  }
  if (hospitalVague || answers.max_hospital_km) {
    constraints.max_hospital_km = extractKm(answers.max_hospital_km) ?? SMART_DEFAULTS.max_hospital_km
  }

  const c = constraints
  const pool = listings.filter((l) => l.city === req.city)
  const results = pool
    .map((l) => ({ l, rent: req.mode === 'short_term' ? l.short_term_rent_inr : l.monthly_rent_inr }))
    .filter(({ l, rent }) =>
      (!c.max_rent_inr || rent <= c.max_rent_inr) &&
      (!c.min_bhk || l.bhk >= c.min_bhk) &&
      (!c.furnished_required || l.is_furnished) &&
      (!c.max_hospital_km || l.nearest_hospital_km <= c.max_hospital_km))
    .map(({ l, rent }) => {
      const ws = winterScore(l, req.mode, c.weights)
      const budget = c.max_rent_inr ? clamp(100 * (1.5 - rent / c.max_rent_inr)) : 50
      const hospital = clamp(100 * (1 - l.nearest_hospital_km / 10))
      return {
        listing: l,
        rent_for_mode_inr: rent,
        winter_score: ws,
        match_score: clamp(0.6 * ws.total + 0.2 * budget + 0.2 * hospital),
        tradeoff_summary: summary(l, rent, req.mode),
      }
    })
    .sort((a, b) => b.match_score - a.match_score)
    .slice(0, 10)

  const notes = []
  if (!pool.length) notes.push(`No listings found for ${req.city}.`)
  else if (!results.length) notes.push('No listings matched every must-have. Try a higher budget or a larger hospital distance.')
  return { status: 'READY', constraints: c, results, notes }
}
