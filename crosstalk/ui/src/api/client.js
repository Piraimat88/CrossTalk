// Low-level helpers for src/api. Pages never import this file; they use src/api/index.js.

// Each function in index.js says whether it answers from src/data/mockData.js or calls the
// API server at API_URL, so mock and real functions can be used side by side.
export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

const TIMEOUT_MS = 10000
const MIN_DELAY_MS = 300
const MAX_DELAY_MS = 700

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// Open the app with ?fail=1 to make every mock call fail (to test error states).
// Read once at load too, because in-app navigation can replace the query string.
const failFromStart = new URLSearchParams(window.location.search).get('fail') === '1'
const shouldFail = () =>
  failFromStart || new URLSearchParams(window.location.search).get('fail') === '1'

// Mock call: short random delay so loading states are visible, then the result.
export async function mockCall(produce) {
  await sleep(MIN_DELAY_MS + Math.random() * (MAX_DELAY_MS - MIN_DELAY_MS))
  if (shouldFail()) throw new Error('Mock request failed (?fail=1)')
  return produce()
}

// GET {API_URL}{path}. Throws on an error answer; the error carries `status` and, when the
// API sent one, its `detail` message.
async function fetchOk(path) {
  // A server that never answers counts as unreachable, so polling cannot get stuck.
  const res = await fetch(`${API_URL}${path}`, { signal: AbortSignal.timeout(TIMEOUT_MS) })
  if (res.ok) return res
  const error = new Error(`${res.status} ${res.statusText} for ${path}`)
  error.status = res.status
  error.detail = await res.json().then(
    (body) => body.detail,
    () => undefined,
  )
  throw error
}

// Real call that returns JSON.
export const request = (path) => fetchOk(path).then((res) => res.json())

// Real call that returns a text body together with the response headers.
export async function requestText(path) {
  const res = await fetchOk(path)
  return { text: await res.text(), headers: res.headers }
}

// Real call that also returns the number of items in all (the X-Total-Count header), for paging.
// total is null if the header is missing.
export async function requestPage(path) {
  const res = await fetchOk(path)
  const total = Number(res.headers.get('X-Total-Count'))
  return { items: await res.json(), total: res.headers.has('X-Total-Count') ? total : null }
}

// One place that picks mock or real, so each endpoint function stays one line.
// mock: true answers from `produce`; false calls the API at `path`.
export const get = (path, produce, { mock = false } = {}) =>
  mock ? mockCall(produce) : request(path)
