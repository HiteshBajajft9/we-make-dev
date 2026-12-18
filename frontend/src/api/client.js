import { API_BASE_URL, USE_MOCK_API } from '../config'
import { mockSearch } from '../mocks/mockApi'

/**
 * POST /search — see API_CONTRACT.md.
 * @param {{stay_type:string, city:string, about:string, strict:string, flexible:string,
 *          clarification_answers?:Record<string,string>|null, use_smart_defaults?:boolean}} request
 * @returns {Promise<{status:'CLARIFY'|'READY', questions?:Array, constraints:Object, results?:Array, notes?:string[]}>}
 */
export async function searchFlats(request) {
  if (USE_MOCK_API) return mockSearch(request)

  const res = await fetch(`${API_BASE_URL}/search`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(body.error || `API error ${res.status}`)
  return body
}
