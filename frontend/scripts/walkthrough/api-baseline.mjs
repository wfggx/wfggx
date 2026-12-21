/** 知识应用线 API 基线走查（真实库 kg_real.db，不做写操作） */
const BASE = process.argv[2] || 'http://127.0.0.1:8765'
const login = await fetch(`${BASE}/api/v1/auth/login`, {
  method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }),
}).then(r => r.json())
const token = login.data.access_token
const H = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }
async function api(path, opts = {}) {
  const t = Date.now()
  const r = await fetch(`${BASE}/api/v1${path}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } })
  const txt = await r.text()
  let j; try { j = JSON.parse(txt) } catch { j = txt }
  return { status: r.status, ms: Date.now() - t, data: j }
}
function brief(o, keys) {
  if (!o || typeof o !== 'object') return o
  const out = {}
  for (const k of keys) if (k in o) out[k] = o[k]
  return out
}
const log = (k, v) => console.log(k, JSON.stringify(v))

// ---- 图谱基线 ----
const docs = await api('/graph/documents')
log('GRAPH_DOCS_STATUS', { status: docs.status, ms: docs.ms, count: docs.data?.data?.items?.length })
log('GRAPH_DOCS', (docs.data?.data?.items || []).map(d => brief(d, ['documentId', 'documentTitle', 'instanceCount', 'versionNo'])))
const all = await api('/graph?maxNodes=200&showWeak=false')
const gd = all.data?.data || {}
log('GRAPH_ALL', { status: all.status, ms: all.ms, nodes: gd.nodes?.length, edges: gd.edges?.length,
  stats: gd.stats, domains: gd.domains?.length, kinds: gd.nodes?.reduce((a, n) => (a[n.kind] = (a[n.kind] || 0) + 1, a), {}) })
log('GRAPH_NODE_SAMPLE', gd.nodes?.[0])
for (const d of (docs.data?.data?.items || [])) {
  const r = await api(`/graph?maxNodes=200&showWeak=false&documentId=${d.documentId}`)
  const x = r.data?.data || {}
  const instances = (x.nodes || []).filter(n => n.kind === 'instance')
  const wrongDoc = instances.filter(n => n.documentId != null && n.documentId !== d.documentId)
  log('GRAPH_BY_DOC', { id: d.documentId, title: d.documentTitle, declared: d.instanceCount,
    status: r.status, ms: r.ms, nodes: x.nodes?.length, edges: x.edges?.length,
    instances: instances.length, wrongDoc: wrongDoc.length, sampleWrong: wrongDoc.slice(0, 2).map(n => brief(n, ['id', 'label', 'documentId'])) })
}
// ---- 视图 ----
const views = await api('/views')
log('VIEWS', { status: views.status, ms: views.ms, shape: Array.isArray(views.data?.data) ? 'array' : typeof views.data?.data,
  count: Array.isArray(views.data?.data) ? views.data.data.length : views.data?.data?.items?.length,
  sample: JSON.stringify(views.data?.data).slice(0, 400) })
const facets = await api('/view-facets')
log('VIEW_FACETS', { status: facets.status, ms: facets.ms, data: facets.data?.data })
const viewCodes = (Array.isArray(views.data?.data) ? views.data.data : views.data?.data?.items || [])
  .map(v => v.code || v.viewCode || v.view_code).filter(Boolean)
const probe = viewCodes.slice(0, 3)
for (const code of probe) {
  const p = await api(`/views/${encodeURIComponent(code)}/projection`)
  const d = p.data?.data || {}
  log('PROJECTION', { code, status: p.status, ms: p.ms, keys: Object.keys(d),
    nodeCount: d.nodes?.length ?? d.shapes?.length ?? d.elements?.length,
    edgeCount: d.edges?.length ?? d.links?.length, sample: JSON.stringify(d).slice(0, 260) })
  const e = await api(`/views/${encodeURIComponent(code)}/edits`)
  const b = await api(`/views/${encodeURIComponent(code)}/bindings`)
  log('VIEW_EDITS_BINDINGS', { code, editsStatus: e.status, edits: JSON.stringify(e.data?.data).slice(0, 200),
    bindingsStatus: b.status, bindings: JSON.stringify(b.data?.data).slice(0, 200) })
}
// ---- 影响 / 裁剪 / 验收 ----
const firstInst = gd.nodes?.find(n => n.kind === 'instance')
if (firstInst) {
  const id = Number(String(firstInst.id).split(':')[1])
  const impact = await api('/impact/analyze', { method: 'POST', body: JSON.stringify({ targetType: 'instance', targetId: id, depth: 2 }) })
  log('IMPACT', { id, status: impact.status, ms: impact.ms, data: brief(impact.data?.data || {}, ['analysisId', 'affectedInstances', 'affectedViews'])?.affectedViews?.length !== undefined
    ? { ...brief(impact.data.data, ['analysisId', 'affectedInstances']), affectedViews: impact.data.data.affectedViews.length, nodes: impact.data.data.nodes?.length }
    : brief(impact.data?.data || {}, ['analysisId', 'affectedInstances', 'affectedViews', 'nodes']) })
  const bad = await api('/impact/analyze', { method: 'POST', body: JSON.stringify({ targetType: 'instance', targetId: 99999999, depth: 2 }) })
  log('IMPACT_BAD_TARGET', { status: bad.status, body: JSON.stringify(bad.data).slice(0, 300) })
}
const preview = await api('/subsets/preview', { method: 'POST', body: JSON.stringify({ domains: [], maxClearance: 3 }) })
log('SUBSET_PREVIEW', { status: preview.status, ms: preview.ms, data: preview.data?.data })
const subs = await api('/subsets')
log('SUBSET_LIST', { status: subs.status, count: Array.isArray(subs.data?.data) ? subs.data.data.length : null,
  sample: JSON.stringify(subs.data?.data).slice(0, 500) })
const rep = await api('/acceptance/report')
log('ACCEPT_REPORT', { status: rep.status, ms: rep.ms, goNoGo: rep.data?.data?.goNoGo,
  passed: rep.data?.data?.passed, total: rep.data?.data?.total,
  checks: (rep.data?.data?.checks || []).map(c => brief(c, ['name', 'passed', 'detail'])) })
const stages = await api('/acceptance/stages')
log('ACCEPT_STAGES', { status: stages.status, count: Array.isArray(stages.data?.data) ? stages.data.data.length : null,
  sample: JSON.stringify(stages.data?.data).slice(0, 600) })
console.log('DONE')
