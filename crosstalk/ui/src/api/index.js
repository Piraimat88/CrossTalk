// The only data source for pages. Each function matches an API endpoint and returns the
// already-joined object a page needs. MOCK below says which functions call the real API
// and which answer from src/data/mockData.js. All of them call the API; set an entry to
// true to work on a page without the API server.
import {
  getAgentSummaries,
  getAlertById,
  getAlerts as selectAlerts,
  getCaseById,
  getCases as selectCases,
  getEvidence as selectEvidence,
  getEvidenceById,
  getEvidenceForCase,
  getNavCounts as selectNavCounts,
  getOpenAlerts,
  getOpenCases,
  getStats,
} from '../data/selectors'
import { get, mockCall, requestPage, requestText } from './client'

// true: answer from mock data. false: call the API server.
const MOCK = {
  overview: false,
  agents: false,
  alerts: false,
  cases: false,
  evidence: false,
  status: false,
}

function found(item, what) {
  if (!item) throw new Error(`${what} not found`)
  return item
}

// Evidence lists carry metadata only; the file body comes from getEvidenceContent.
const withoutContent = ({ content: _content, ...meta }) => meta // eslint-disable-line no-unused-vars

// GET /api/overview
export const getOverview = () =>
  get(
    '/api/overview',
    () => ({
      stats: getStats(),
      navCounts: selectNavCounts(),
      latestAlerts: selectAlerts().slice(0, 5),
      openCases: getOpenCases(),
      agents: getAgentSummaries(),
      openAlertCount: getOpenAlerts().length,
    }),
    { mock: MOCK.overview },
  )

// Just the counts for the sidebar (same call as the overview, so both stay in step).
export const getNavCounts = () => getOverview().then((overview) => overview.navCounts)

// GET /api/status, as { live }: was there file activity in the last 60 seconds?
// It is worked out here so that the answer changes as the last event gets older.
const LIVE_WINDOW_MS = 60000

export const getStatus = () =>
  get('/api/status', () => ({ latest_event_at: null }), { mock: MOCK.status }).then(
    ({ latest_event_at: latest }) => ({
      live: latest != null && Date.now() - Date.parse(latest) <= LIVE_WINDOW_MS,
    }),
  )

// GET /api/agents
export const getAgents = () => get('/api/agents', () => getAgentSummaries(), { mock: MOCK.agents })

// GET /api/alerts: newest first, each with agents, roles, file, method, score, case.
// The API pages its answer (X-Total-Count says how many there are in all). The page filters
// and counts the whole list, so this reads every page, up to MAX_ALERTS.
const PAGE_SIZE = 200
const MAX_ALERTS = 1000

async function getAllAlerts() {
  const alerts = []
  let total = Infinity
  while (alerts.length < total && alerts.length < MAX_ALERTS) {
    const page = await requestPage(`/api/alerts?limit=${PAGE_SIZE}&offset=${alerts.length}`)
    alerts.push(...page.items)
    // Without a total, a short page means the last one.
    total = page.total ?? (page.items.length < PAGE_SIZE ? alerts.length : Infinity)
    if (page.items.length === 0) break
  }
  return alerts
}

export const getAlerts = () => (MOCK.alerts ? mockCall(() => selectAlerts()) : getAllAlerts())

// GET /api/alerts/{id}
export const getAlert = (id) =>
  get(`/api/alerts/${id}`, () => found(getAlertById(id), 'Alert'), { mock: MOCK.alerts })

// GET /api/cases: newest first, each with agents + roles, timeline, evidence_count.
export const getCases = () => get('/api/cases', () => selectCases(), { mock: MOCK.cases })

// GET /api/cases/{id}
export const getCase = (id) => get(`/api/cases/${id}`, () => found(getCaseById(id), 'Case'), { mock: MOCK.cases })

// GET /api/cases/{id}/evidence
// The API answers 404 for a case that does not exist: that is an empty list here.
export const getCaseEvidence = (caseId) =>
  get(`/api/cases/${caseId}/evidence`, () => getEvidenceForCase(caseId).map(withoutContent), {
    mock: MOCK.evidence,
  }).catch((error) => {
    if (error.status === 404) return []
    throw error
  })

// GET /api/evidence
export const getEvidenceList = () =>
  get('/api/evidence', () => selectEvidence().map(withoutContent), { mock: MOCK.evidence })

// GET /api/evidence/{id}/content
// Returns { evidenceId, text, size, hashOk, truncated }. The body is the text; the rest
// comes from the X-Evidence-* headers. size is the file's size on disk now.
export async function getEvidenceContent(id) {
  if (MOCK.evidence) {
    return mockCall(() => {
      const file = found(getEvidenceById(id), 'Evidence')
      return {
        evidenceId: id,
        text: file.content,
        size: file.size_bytes,
        hashOk: true,
        truncated: false,
      }
    })
  }
  const { text, headers } = await requestText(`/api/evidence/${id}/content`)
  return {
    evidenceId: id,
    text,
    size: Number(headers.get('X-Evidence-Size')),
    hashOk: headers.get('X-Evidence-Hash-Ok') === 'true',
    truncated: headers.get('X-Evidence-Truncated') === 'true',
  }
}
