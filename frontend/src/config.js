// Single place for runtime switches. Vite exposes only VITE_* vars to the browser.
const env = import.meta.env

// Default to mock so a fresh clone runs with zero setup.
export const USE_MOCK_API = (env.VITE_USE_MOCK_API ?? 'true').toLowerCase() !== 'false'
export const API_BASE_URL = (env.VITE_API_BASE_URL ?? 'http://localhost:8787').replace(/\/$/, '')

export const CITIES = [
  { id: 'Gurgaon', label: 'Gurgaon', center: [28.4595, 77.0266] },
  { id: 'Mumbai', label: 'Mumbai', center: [19.076, 72.8777] },
]

export const MODES = [
  { id: '1_month', label: '1-Month Winter Stay', hint: 'Live forecast' },
  { id: 'long_term', label: 'Long-Term Rent', hint: '3-winter history (Nov–Feb)' },
  { id: 'buy', label: 'Buy', hint: 'Sale price + 3-winter history' },
]

// Averages of our 50 homes per city (data-pipeline/data/processed/enriched_listings.json, winter_historical),
// scored with the formulas and default weights in backend/src/scoring.py.
export const CITY_WINTER = [
  { city: 'Gurgaon', score: 52, air: 61, fog: 30, rain: 64, aqi: 188, fogDays: 42, rainMm: 36 },
  { city: 'Mumbai', score: 87, air: 84, fog: 91, rain: 91, aqi: 146, fogDays: 5, rainMm: 9 },
]
