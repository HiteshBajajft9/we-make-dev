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
    /(?:under|below|max|upto|up to|within|budget|less than|<)\s*(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*(k|lakh|lac|crore|cr)?\b/g,
    /(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)\s*(k|lakh|lac|crore|cr)?\b/g,
    /\b(\d+(?:\.\d+)?)\s*(k|lakh|lac|crore|cr)\b/g,
  ]
  for (const p of patterns) {
    for (const m of t.matchAll(p)) {
      let v = parseFloat(m[1].replace(/,/g, ''))
      if (m[2] === 'k') v *= 1000
      if (m[2] === 'lakh' || m[2] === 'lac') v *= 100000
      if (m[2] === 'crore' || m[2] === 'cr') v *= 10000000
      if (v >= 1000) return Math.round(v)
    }
  }
  return null
}

const extractKm = (text) => {
  const m = String(text ?? '').toLowerCase().match(/(\d+(?:\.\d+)?)\s*(?:km|kms)?/)
  return m ? parseFloat(m[1]) : null
}

function parse(req, stayType) {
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
  if (stayType !== 'buy' && constraints.max_rent_inr == null) questions.push(QUESTIONS.max_rent_inr)
  if (hospitalStrict && hospitalKm == null) questions.push(QUESTIONS.max_hospital_km)
  return { constraints, questions, hospitalVague: hospitalStrict && hospitalKm == null }
}

function componentScore(value, calculate) {
  return value == null ? 50 : clamp(calculate(value))
}

function winterScore(l, stayType, w) {
  const h = l.winter_historical || {}
  const live = l.winter_live || {}
  const short = stayType === '1_month'
  let pm25 = h.avg_pm25
  if (short) {
    const pmValues = [live.forecast_7d_avg_pm25, live.past_30d_avg_pm25].filter((value) => value != null)
    pm25 = pmValues.length ? pmValues.reduce((sum, value) => sum + value, 0) / pmValues.length : null
  }
  const fogValue = short ? live.forecast_16d_fog_days : h.fog_days_per_winter
  const fog = componentScore(fogValue, (value) => 100 * (1 - value / (short ? 10 : 40)))
  const aqi = componentScore(pm25, (value) => 100 * (1 - (value - 15) / 235))
  const rain = componentScore(h.avg_winter_rain_mm, (value) => 100 * (1 - value / 100))
  const weights = w || { aqi: 0.5, fog: 0.3, rain: 0.2 }
  const total = clamp((aqi * weights.aqi + fog * weights.fog + rain * weights.rain) /
    (weights.aqi + weights.fog + weights.rain))
  return { total, aqi, fog, rain, basis: short ? 'live_forecast' : 'historical_3yr' }
}

function airLabel(pm25) {
  if (pm25 <= 35) return 'good'
  if (pm25 <= 60) return 'moderate'
  if (pm25 <= 120) return 'poor'
  return 'very poor'
}

function formatPrice(price, stayType) {
  if (price == null) return 'Price unavailable'
  if (stayType === 'buy') {
    if (price >= 10000000) return `₹${(price / 10000000).toFixed(2)} crore`
    return `₹${(price / 100000).toFixed(2)} lakh`
  }
  return `₹${price.toLocaleString('en-IN')}/mo`
}

function summary(l, price, stayType) {
  const short = stayType === '1_month'
  const live = l.winter_live || {}
  const h = l.winter_historical || {}
  let pm25 = h.avg_pm25
  if (short) {
    const pmValues = [live.forecast_7d_avg_pm25, live.past_30d_avg_pm25].filter((value) => value != null)
    pm25 = pmValues.length ? pmValues.reduce((sum, value) => sum + value, 0) / pmValues.length : null
  }
  const fog = short ? live.forecast_16d_fog_days : h.fog_days_per_winter
  const hospital = l.nearest_hospital_km == null ? 'hospital data unavailable' :
    `${l.nearest_hospital_km} km to ${l.nearest_hospital_name ?? 'nearest hospital'}`
  const air = pm25 == null ? 'air data unavailable' : `air is ${airLabel(pm25)} (PM2.5 ~${pm25})`
  const fogText = fog == null ? 'fog data unavailable' : `~${fog} fog days ${short ? 'in the next 16 days' : 'per winter'}`
  return `[mock] ${formatPrice(price, stayType)}, ${hospital}; ${air} with ${fogText}.`
}

export async function mockSearch(req) {
  await new Promise((r) => setTimeout(r, DELAY_MS))
  const stayType = req.stay_type || ({ short_term: '1_month' }[req.mode])
  if (!['1_month', 'long_term', 'buy'].includes(stayType)) throw new Error('stay_type must be 1_month, long_term or buy')

  const { constraints, questions, hospitalVague } = parse(req, stayType)
  const answers = req.clarification_answers || {}
  const answered = Object.keys(answers).length > 0 || req.use_smart_defaults

  if (questions.length && !answered) return { status: 'CLARIFY', questions, constraints }

  if (constraints.max_rent_inr == null && answers.max_rent_inr) {
    constraints.max_rent_inr = extractRupees(`budget ${answers.max_rent_inr}`) ??
      (stayType === 'buy' ? null : SMART_DEFAULTS.max_rent_inr)
  }
  if (stayType !== 'buy' && constraints.max_rent_inr == null && req.use_smart_defaults) {
    constraints.max_rent_inr = SMART_DEFAULTS.max_rent_inr
  }
  if (hospitalVague || answers.max_hospital_km) {
    constraints.max_hospital_km = extractKm(answers.max_hospital_km) ?? SMART_DEFAULTS.max_hospital_km
  }

  const c = constraints
  const pool = listings.filter((l) => l.city === req.city && (l.stay_types || []).includes(stayType))
  const results = pool
    .map((l) => ({
      l,
      price: stayType === '1_month' ? l.short_term_rent_inr :
        stayType === 'long_term' ? l.monthly_rent_inr : l.sale_price_inr,
    }))
    .filter(({ l, price }) =>
      (!c.max_rent_inr || (price != null && price <= c.max_rent_inr)) &&
      (!c.min_bhk || l.bhk >= c.min_bhk) &&
      (!c.furnished_required || l.is_furnished === true) &&
      (!c.max_hospital_km || (l.nearest_hospital_km != null && l.nearest_hospital_km <= c.max_hospital_km)))
    .map(({ l, price }) => {
      const ws = winterScore(l, stayType, c.weights)
      const budget = c.max_rent_inr > 0 && price != null ? clamp(100 * (1.5 - price / c.max_rent_inr)) : 50
      const hospital = l.nearest_hospital_km == null ? 50 : clamp(100 * (1 - l.nearest_hospital_km / 10))
      return {
        listing: l,
        price_inr: price,
        winter_score: ws,
        match_score: clamp(0.6 * ws.total + 0.2 * budget + 0.2 * hospital),
        tradeoff_summary: summary(l, price, stayType),
      }
    })
    .sort((a, b) => {
      const preferred = typeof c.near_locality === 'string'
        ? c.near_locality.trim().toLowerCase()
        : ''
      const aLocality = typeof a.listing?.locality === 'string'
        ? a.listing.locality.split(',')[0].trim().toLowerCase()
        : ''
      const bLocality = typeof b.listing?.locality === 'string'
        ? b.listing.locality.split(',')[0].trim().toLowerCase()
        : ''
      const aExact = preferred !== '' && aLocality === preferred
      const bExact = preferred !== '' && bLocality === preferred
      if (aExact !== bExact) return aExact ? -1 : 1
      return b.match_score - a.match_score
    })
    .slice(0, 10)

  const notes = []
  if (!pool.length) notes.push(`No listings found for ${req.city}.`)
  else if (!results.length) notes.push('No listings matched every must-have. Try a higher budget or a larger hospital distance.')
  return { status: 'READY', constraints: c, results, notes }
}
