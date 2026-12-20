// Fake POST /search used when VITE_USE_MOCK_API=true.
// Mirrors backend/src (rules parser + scoring) closely enough for UI work.
// The backend is the source of truth; keep response SHAPES in sync with API_CONTRACT.md.
import listings from './listings.json'

const DELAY_MS = 600
// Simplified version of backend/src/places.py.
const PLACES = {
  hospital: { words: /\bhospitals?\b|\bclinics?\b/, nearbyKm: 3, label: 'a hospital' },
  station: { words: /\bmetro\b|\bstations?\b|\btrains?\b/, nearbyKm: 3, label: 'a metro/train station' },
  park: { words: /\bparks?\b|\bgardens?\b/, nearbyKm: 1, label: 'a park' },
}
const placeKm = (l, place) => l.nearby_pois?.[place]?.nearest_km ?? null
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

// The mock only knows the areas of our own listings; the backend has a full list (areas.json).
const areaName = (l) => l.locality.split(',')[0].trim()

function kmFrom(l, name) {
  const at = name && listings.find((other) => areaName(other) === name)
  if (!at) return null
  const rad = Math.PI / 180
  const x = (l.lng - at.lng) * Math.cos(at.lat * rad)
  return Math.round(Math.hypot(x, l.lat - at.lat) * rad * 6371 * 10) / 10
}

function findArea(text, city) {
  const names = listings.filter((l) => l.city === city).map(areaName).sort((a, b) => b.length - a.length)
  const name = names.find((n) => text.includes(n.toLowerCase()))
  return name ? { name } : null
}

function parse(req) {
  const { about = '', strict = '' } = req
  const all = `${about}, ${strict}`.toLowerCase()
  const s = strict.toLowerCase()
  const health = HEALTH.some((w) => all.includes(w))
  const w = health ? { aqi: 0.7, fog: 0.2, rain: 0.1 } : { aqi: 0.5, fog: 0.3, rain: 0.2 }
  if (/fog|visibility|commute|flight/.test(all)) w.fog += 0.1
  if (/\brain|\bdry\b|\bdamp/.test(all)) w.rain += 0.1
  const sum = w.aqi + w.fog + w.rain
  const weights = Object.fromEntries(Object.entries(w).map(([k, v]) => [k, +(v / sum).toFixed(2)]))

  const maxKm = Object.fromEntries(Object.entries(PLACES).map(([place, { words, nearbyKm }]) => {
    const phrase = s.split(/,|;|\band\b/).find((part) => words.test(part))
    const distance = phrase?.match(/\d+(?:\.\d+)?\s*km/)
    return [`max_${place}_km`, phrase == null ? null : distance ? parseFloat(distance[0]) : nearbyKm]
  }))
  const bhk = s.match(/(\d)\s*-?\s*bhk/)
  const area = findArea(all, req.city)

  const constraints = {
    max_rent_inr: extractRupees(strict) ?? extractRupees(about),
    min_bhk: bhk ? Number(bhk[1]) : null,
    furnished_required: s.includes('furnished') && !/(un|semi)[- ]?furnished/.test(s),
    ...maxKm,
    weather_mentioned: Object.entries({
      air: health || /smog|pollut|\baqi\b|clean air|weather/.test(all),
      fog: /\bfog|smog|weather/.test(all),
      rain: /\brain|\bdry\b|\bdamp|weather/.test(all),
    }).filter(([, on]) => on).map(([part]) => part),
    wanted_places: Object.keys(PLACES).filter((place) => PLACES[place].words.test(all)),
    health_sensitive: health,
    near_locality: area?.name ?? null,
    max_area_km: area && s.includes(area.name.toLowerCase()) ? 5 : null,
    unknown_area: null,
    weights,
  }
  return constraints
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
  const fog = componentScore(fogValue, (value) => 100 * (1 - value / (short ? 10 : 60)))
  const aqi = componentScore(pm25, (value) => 100 * (1 - (value - 15) / 235))
  const rain = componentScore(h.avg_winter_rain_mm, (value) => 100 * (1 - value / 100))
  const weights = w || { aqi: 0.5, fog: 0.3, rain: 0.2 }
  const total = clamp((aqi * weights.aqi + fog * weights.fog + rain * weights.rain) /
    (weights.aqi + weights.fog + weights.rain))
  return { total, aqi, fog, rain, basis: short ? 'live_forecast' : 'historical_3yr' }
}

// Each thing not mentioned gets 7%; the mentioned ones share the rest equally (see backend scoring.py).
function matchScore(l, ws, price, c) {
  const parts = { winter: ws.total }
  const areaKm = kmFrom(l, c.near_locality)
  for (const place of Object.keys(PLACES)) parts[place] = componentScore(placeKm(l, place), (km) => 100 * (1 - km / 5))
  const mentioned = new Set(c.wanted_places)
  if (c.weather_mentioned.length) mentioned.add('winter')
  if (areaKm != null) {
    parts.area = clamp(100 * (1 - areaKm / 10))
    mentioned.add('area')
  }
  if (c.max_rent_inr > 0) {
    parts.budget = price != null && price <= c.max_rent_inr ? 100 : 0
    mentioned.add('budget')
  }
  const names = Object.keys(parts)
  const each = mentioned.size ? (1 - 0.07 * (names.length - mentioned.size)) / mentioned.size : 0
  return clamp(names.reduce((sum, name) =>
    sum + parts[name] * (!mentioned.size ? 1 / names.length : mentioned.has(name) ? each : 0.07), 0))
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

function summary(l, price, stayType, c) {
  const facts = [formatPrice(price, stayType)]
  if (c.near_locality) facts.push(`${kmFrom(l, c.near_locality)} km from ${c.near_locality}`)
  for (const place of c.wanted_places) {
    if (l.nearby_pois?.[place]) facts.push(`${l.nearby_pois[place].nearest_km} km to ${l.nearby_pois[place].nearest_name}`)
  }
  const pm25 = stayType === '1_month' ? l.winter_live?.past_30d_avg_pm25 : l.winter_historical?.avg_pm25
  if (c.weather_mentioned.includes('air') && pm25 != null) facts.push(`air is ${airLabel(pm25)} (PM2.5 ~${pm25})`)
  return `[mock] ${facts.join('; ')}.`
}

export async function mockSearch(req) {
  await new Promise((r) => setTimeout(r, DELAY_MS))
  const stayType = req.stay_type || ({ short_term: '1_month' }[req.mode])
  if (!['1_month', 'long_term', 'buy'].includes(stayType)) throw new Error('stay_type must be 1_month, long_term or buy')

  const c = parse(req)
  const pool = listings.filter((l) => l.city === req.city && (l.stay_types || []).includes(stayType))
  const results = pool
    .map((l) => ({
      l,
      price: stayType === '1_month' ? l.short_term_rent_inr :
        stayType === 'long_term' ? l.monthly_rent_inr : l.sale_price_inr,
    }))
    .filter(({ l, price }) =>
      (c.max_area_km == null || kmFrom(l, c.near_locality) <= c.max_area_km) &&
      (!c.max_rent_inr || (price != null && price <= c.max_rent_inr)) &&
      (!c.min_bhk || l.bhk >= c.min_bhk) &&
      (!c.furnished_required || l.is_furnished === true) &&
      Object.keys(PLACES).every((place) => c[`max_${place}_km`] == null ||
        (placeKm(l, place) != null && placeKm(l, place) <= c[`max_${place}_km`])))
    .map(({ l, price }) => {
      const ws = winterScore(l, stayType, c.weights)
      return {
        listing: l,
        price_inr: price,
        winter_score: ws,
        area_km: kmFrom(l, c.near_locality),
        match_score: matchScore(l, ws, price, c),
        tradeoff_summary: summary(l, price, stayType, c),
      }
    })
    .sort((a, b) => b.winter_score.total - a.winter_score.total || b.match_score - a.match_score)

  const notes = []
  if (!pool.length) notes.push(`No listings found for ${req.city}.`)
  else if (!results.length) notes.push('No listings matched every must-have. Try relaxing one of them.')
  const limits = Object.keys(PLACES).filter((place) => c[`max_${place}_km`] != null)
    .map((place) => `${c[`max_${place}_km`]} km of ${PLACES[place].label}`)
  if (c.max_area_km != null) limits.push(`${c.max_area_km} km of ${c.near_locality}`)
  if (limits.length) notes.push(`Only homes within ${limits.join(' and ')} are shown.`)
  return { status: 'READY', constraints: c, results, notes }
}
