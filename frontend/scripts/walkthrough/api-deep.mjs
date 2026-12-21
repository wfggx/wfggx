/** 深度 API 校验：全量图谱、子图跳数、52 视图投影、校核规则 V1~V11（仅用必失败载荷，不写库） */
const BASE = process.argv[2] || 'http://127.0.0.1:8765'
const login = await fetch(`${BASE}/api/v1/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
async function api(path, opts = {}) {
  const t = Date.now(); const r = await fetch(`${BASE}/api/v1${path}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } })
  const txt = await r.text(); let j; try { j = JSON.parse(txt) } catch { j = txt }
  return { status: r.status, ms: Date.now() - t, data: j }
}
const log = (k, v) => console.log(k, JSON.stringify(v))

// 全量（maxNodes 上限 1000）
for (const q of ['maxNodes=1000&showWeak=false', 'maxNodes=1000&showWeak=false&documentId=3', 'maxNodes=1000&showWeak=false&documentId=1']) {
  const r = await api(`/graph?${q}`); const d = r.data?.data || {}
  const inst = (d.nodes || []).filter(n => n.kind === 'instance')
  const byDoc = inst.reduce((a, n) => (a[n.documentTitle || '?'] = (a[n.documentTitle || '?'] || 0) + 1, a), {})
  log('GRAPH_FULL', { q, status: r.status, ms: r.ms, nodes: d.nodes?.length, edges: d.edges?.length, stats: d.stats, byDoc })
}
// 子图跳数
const g = (await api('/graph?maxNodes=1000&showWeak=false')).data?.data || {}
const pick = g.nodes?.filter(n => n.kind === 'instance' && (n.documentTitle || '').includes('ATP')).slice(0, 1)[0] || g.nodes?.find(n => n.kind === 'instance')
if (pick) {
  for (const hops of [1, 2, 3]) {
    const r = await api(`/graph/subgraph?nodeKey=${encodeURIComponent(pick.id)}&hops=${hops}&maxNodes=1000`)
    const d = r.data?.data || {}
    const ids = new Set((d.nodes || []).map(n => n.id))
    const badEdges = (d.edges || []).filter(e => !ids.has(e.source) || !ids.has(e.target)).length
    log('SUBGRAPH', { root: pick.id, hops, status: r.status, ms: r.ms, stats: d.stats,
      nodes: d.nodes?.length, edges: d.edges?.length, danglingEdges: badEdges })
  }
}
// 52 视图投影全量
const views = (await api('/views')).data?.data || []
let okN = 0, fail = [], emptyN = 0
const distribution = {}
for (const v of views) {
  const r = await api(`/views/${encodeURIComponent(v.code)}/projection`)
  const d = r.data?.data || {}
  distribution[d.presentation || d.mode || '?'] = (distribution[d.presentation || d.mode || '?'] || 0) + 1
  if (r.status === 200) okN++; else fail.push({ code: v.code, status: r.status, body: JSON.stringify(r.data).slice(0, 120) })
  const serial = JSON.stringify(d.data ?? d)
  if (serial.length < 80) emptyN++
}
log('PROJECTION_ALL', { total: views.length, ok: okN, fail, nearEmpty: emptyN, distribution })
// 校核规则：用必失败载荷验证拦截（不产生写入）
const badCases = [
  { name: 'V1_V2_自环', nodes: [{ nodeId: 'manual:v1test', x: 10, y: 10, label: '校核测试节点' }], edges: [{ source: 'manual:v1test', target: 'manual:v1test' }] },
  { name: 'V6_手工节点无名称', nodes: [{ nodeId: 'manual:v6test', x: 10, y: 10 }], edges: [] },
  { name: 'V10_未绑定节点', nodes: [{ nodeId: 'manual:v10test', x: 10, y: 10, label: '未绑定测试节点' }], edges: [] },
]
for (const c of badCases) {
  const r = await api('/graph/edits', { method: 'POST', body: JSON.stringify(c) })
  log('VALIDATION', { case: c.name, status: r.status, body: JSON.stringify(r.data).slice(0, 500) })
}
// 读取编辑层确认未被写入
const after = await api('/graph/edits')
log('EDITS_AFTER_INVALID', { status: after.status, body: JSON.stringify(after.data?.data).slice(0, 300) })
console.log('DONE')
