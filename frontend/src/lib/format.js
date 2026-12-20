export const formatINR = (n) => n == null ? 'Price unavailable' : `₹${Number(n).toLocaleString('en-IN')}`

export function formatPrice(priceInr, stayType) {
  if (priceInr == null) return 'Price unavailable'
  if (stayType === 'buy') {
    const crores = priceInr / 10000000
    if (crores >= 1) {
      return `₹${crores.toFixed(crores % 1 ? 2 : 0)} crore`
    }
    return `₹${(priceInr / 100000).toFixed(2)} lakh`
  }
  return `${formatINR(priceInr)}/mo`
}

// bhk 0 means studio / 1 RK (AGENTS.md section 3B).
export const formatBhk = (bhk) => (Number(bhk) === 0 ? 'Studio' : `${bhk} BHK`)

export function formatFurnishing(listing) {
  const labels = { furnished: 'Furnished', semi_furnished: 'Semi-furnished', unfurnished: 'Unfurnished' }
  return labels[listing?.furnishing] ?? null
}

export function getAqi(listing, mode) {
  const live = mode === '1_month'
  const value = live ? listing?.winter_live?.current_aqi : listing?.winter_historical?.avg_aqi
  return Number.isFinite(value) ? { label: live ? 'AQI now' : 'Average AQI', value } : null
}

export function formatWinterBasis(basis) {
  if (basis === 'live_forecast') return 'Live forecast + last 30 days'
  if (basis === 'historical_3yr') return '3-year winter history'
  return null
}

export function getPoiEntries(listing) {
  const nearbyPois = listing?.nearby_pois || {}
  return ['hospital', 'station', 'park'].flatMap((type) => {
    const poi = nearbyPois[type]
    if (typeof poi?.nearest_name !== 'string' || poi.nearest_name.trim() === '') return []
    if (poi.nearest_km == null || poi.nearest_km === '') return []
    const distance = Number(poi.nearest_km)
    if (!Number.isFinite(distance)) return []
    return [{
      type,
      label: type === 'station' ? 'Station' : type[0].toUpperCase() + type.slice(1),
      name: poi.nearest_name.trim() === 'Unnamed Park' ? 'a park' : poi.nearest_name.trim(),
      distance,
      count: poi.count_2km ?? 0,
    }]
  })
}

// 0–100 score -> Tailwind colour classes + map colour
export function scoreTone(score) {
  if (score >= 70) return { text: 'text-emerald-700', bg: 'bg-emerald-100', hex: '#059669' }
  if (score >= 45) return { text: 'text-amber-700', bg: 'bg-amber-100', hex: '#d97706' }
  return { text: 'text-rose-700', bg: 'bg-rose-100', hex: '#e11d48' }
}
