// Single place for runtime switches. Vite exposes only VITE_* vars to the browser.
const env = import.meta.env

// Default to mock so a fresh clone runs with zero setup.
export const USE_MOCK_API = (env.VITE_USE_MOCK_API ?? 'true').toLowerCase() !== 'false'
export const API_BASE_URL = (env.VITE_API_BASE_URL ?? 'http://localhost:8787').replace(/\/$/, '')

export const CITIES = [
  { id: 'Delhi-NCR', label: 'Delhi-NCR', center: [28.55, 77.15] },
  { id: 'Bangalore', label: 'Bangalore', center: [12.96, 77.64] },
]

export const MODES = [
  { id: 'short_term', label: '1-Month Winter Stay', hint: 'Live 14-day forecast' },
  { id: 'long_term', label: 'Long-Term', hint: '3-winter history (Nov–Feb)' },
]
