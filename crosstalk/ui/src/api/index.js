// The only data source for pages. Each function matches an API endpoint and returns the
// already-joined object a page needs. MOCK below says which functions call the real API
// and which still answer from src/data/mockData.js. Cases and evidence stay on mock data
// until Sprint 5 (#61): to move one to the API, set its entry to false.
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
import { get, mockCall, requestPage } from './client'

// true: answer from mock data. false: call the API server.
const MOCK = {
  overview: false,
  agents: false,
  alerts: false,
  cases: true,
  evidence: true,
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
export const getCaseEvidence = (caseId) =>
  get(`/api/cases/${caseId}/evidence`, () => getEvidenceForCase(caseId).map(withoutContent), {
    mock: MOCK.evidence,
  })

// GET /api/evidence
export const getEvidenceList = () =>
  get('/api/evidence', () => selectEvidence().map(withoutContent), { mock: MOCK.evidence })

// GET /api/evidence/{id}/content: the file text.
export const getEvidenceContent = (id) =>
  get(`/api/evidence/${id}/content`, () => found(getEvidenceById(id), 'Evidence').content, {
    mock: MOCK.evidence,
    text: true,
  })
