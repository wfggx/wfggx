/** 知识应用线 API 基线走查（真实库 kg_real.db，不做写操作） */
const BASE = process.argv[2] || 'http://127.0.0.1:8765'
// 声明 login：后端接口客户端
const login = await fetch(`${BASE}/api/v1/auth/login`, {
  // 处理请求头
  method: 'POST', headers: { 'Content-Type': 'application/json' },
  // 处理请求体、JSON 编解码
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }),
// 调用后端接口：}).then(r => r.json())，获取或写入真实数据
}).then(r => r.json())
// 声明 令牌：令牌
const token = login.data.access_token
// 声明 H：令牌
const H = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }
// 定义处理逻辑：函数要素、后端接口客户端，封装可复用行为
async function api(path, opts = {}) {
  // 声明 t：日期时间
  const t = Date.now()
  // 声明 r：请求头、后端接口客户端
  const r = await fetch(`${BASE}/api/v1${path}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } })
  // 声明 txt：保存当前计算或界面状态
  const txt = await r.text()
  // 处理JSON 编解码
  let j; try { j = JSON.parse(txt) } catch { j = txt }
  // 返回状态、日期时间，交付给调用方或渲染层
  return { status: r.status, ms: Date.now() - t, data: j }
}
// 定义处理逻辑：函数要素，封装可复用行为
function brief(o, keys) {
  // 条件分支：if (!o || typeof o !== 'object') return o，按判定结果选择执行路径
  if (!o || typeof o !== 'object') return o
  // 声明 out：保存当前计算或界面状态
  const out = {}
  // 遍历处理：for (const k of keys) if (k in o) out[k] = o[k]，逐项生成或校验结果
  for (const k of keys) if (k in o) out[k] = o[k]
  // 返回return out，交付给调用方或渲染层
  return out
}
// 声明 log：控制台输出、JSON 编解码
const log = (k, v) => console.log(k, JSON.stringify(v))

// ---- 图谱基线 ----
const docs = await api('/graph/documents')
// 处理状态、数据条目
log('GRAPH_DOCS_STATUS', { status: docs.status, ms: docs.ms, count: docs.data?.data?.items?.length })
// 遍历处理：文档标识、数据条目，逐项生成或校验结果
log('GRAPH_DOCS', (docs.data?.data?.items || []).map(d => brief(d, ['documentId', 'documentTitle', 'instanceCount', 'versionNo'])))
// 声明 all：图谱、后端接口客户端
const all = await api('/graph?maxNodes=200&showWeak=false')
// 声明 gd：保存当前计算或界面状态
const gd = all.data?.data || {}
// 处理状态
log('GRAPH_ALL', { status: all.status, ms: all.ms, nodes: gd.nodes?.length, edges: gd.edges?.length,
  // 处理领域来源集合
  stats: gd.stats, domains: gd.domains?.length, kinds: gd.nodes?.reduce((a, n) => (a[n.kind] = (a[n.kind] || 0) + 1, a), {}) })
// 处理log('GRAPH_NODE_SAMPLE', gd.nodes?.[0])
log('GRAPH_NODE_SAMPLE', gd.nodes?.[0])
// 遍历处理：数据条目，逐项生成或校验结果
for (const d of (docs.data?.data?.items || [])) {
  // 声明 r：文档标识、图谱、后端接口客户端
  const r = await api(`/graph?maxNodes=200&showWeak=false&documentId=${d.documentId}`)
  // 声明 x：保存当前计算或界面状态
  const x = r.data?.data || {}
  // 声明 instances：知识实例
  const instances = (x.nodes || []).filter(n => n.kind === 'instance')
  // 声明 wrongDoc：文档标识
  const wrongDoc = instances.filter(n => n.documentId != null && n.documentId !== d.documentId)
  // 处理文档标识、标题
  log('GRAPH_BY_DOC', { id: d.documentId, title: d.documentTitle, declared: d.instanceCount,
    // 处理状态
    status: r.status, ms: r.ms, nodes: x.nodes?.length, edges: x.edges?.length,
    // 遍历处理：文档标识、中文字段标签映射，逐项生成或校验结果
    instances: instances.length, wrongDoc: wrongDoc.length, sampleWrong: wrongDoc.slice(0, 2).map(n => brief(n, ['id', 'label', 'documentId'])) })
}
// ---- 视图 ----
const views = await api('/views')
// 处理状态、数组工具
log('VIEWS', { status: views.status, ms: views.ms, shape: Array.isArray(views.data?.data) ? 'array' : typeof views.data?.data,
  // 处理数据条目、数组工具
  count: Array.isArray(views.data?.data) ? views.data.data.length : views.data?.data?.items?.length,
  // 处理JSON 编解码
  sample: JSON.stringify(views.data?.data).slice(0, 400) })
// 声明 facets：视图、后端接口客户端
const facets = await api('/view-facets')
// 处理状态
log('VIEW_FACETS', { status: facets.status, ms: facets.ms, data: facets.data?.data })
// 声明 viewCodes：数据条目、数组工具
const viewCodes = (Array.isArray(views.data?.data) ? views.data.data : views.data?.data?.items || [])
  // 遍历处理：DoDAF 视图码、编码，逐项生成或校验结果
  .map(v => v.code || v.viewCode || v.view_code).filter(Boolean)
// 声明 probe：保存当前计算或界面状态
const probe = viewCodes.slice(0, 3)
// 遍历处理：编码，逐项生成或校验结果
for (const code of probe) {
  // 声明 p：编码、后端接口客户端
  const p = await api(`/views/${encodeURIComponent(code)}/projection`)
  // 声明 d：保存当前计算或界面状态
  const d = p.data?.data || {}
  // 处理状态、对象工具、编码
  log('PROJECTION', { code, status: p.status, ms: p.ms, keys: Object.keys(d),
    // 处理nodeCount: d.nodes?.length ?? d.shapes?.length ?? d.elements?.le
    nodeCount: d.nodes?.length ?? d.shapes?.length ?? d.elements?.length,
    // 处理JSON 编解码
    edgeCount: d.edges?.length ?? d.links?.length, sample: JSON.stringify(d).slice(0, 260) })
  // 声明 e：编码、后端接口客户端
  const e = await api(`/views/${encodeURIComponent(code)}/edits`)
  // 声明 b：编码、后端接口客户端
  const b = await api(`/views/${encodeURIComponent(code)}/bindings`)
  // 处理状态、编码、JSON 编解码
  log('VIEW_EDITS_BINDINGS', { code, editsStatus: e.status, edits: JSON.stringify(e.data?.data).slice(0, 200),
    // 处理状态、JSON 编解码
    bindingsStatus: b.status, bindings: JSON.stringify(b.data?.data).slice(0, 200) })
}
// ---- 影响 / 裁剪 / 验收 ----
const firstInst = gd.nodes?.find(n => n.kind === 'instance')
// 条件分支：if (firstInst) {，按判定结果选择执行路径
if (firstInst) {
  // 声明 id：字符串工具、数值工具
  const id = Number(String(firstInst.id).split(':')[1])
  // 声明 影响分析：知识实例、影响分析、请求体、JSON 编解码、后端接口客户端
  const impact = await api('/impact/analyze', { method: 'POST', body: JSON.stringify({ targetType: 'instance', targetId: id, depth: 2 }) })
  // 处理状态、影响分析
  log('IMPACT', { id, status: impact.status, ms: impact.ms, data: brief(impact.data?.data || {}, ['analysisId', 'affectedInstances', 'affectedViews'])?.affectedViews?.length !== undefined
    // 处理影响分析
    ? { ...brief(impact.data.data, ['analysisId', 'affectedInstances']), affectedViews: impact.data.data.affectedViews.length, nodes: impact.data.data.nodes?.length }
    // 处理影响分析
    : brief(impact.data?.data || {}, ['analysisId', 'affectedInstances', 'affectedViews', 'nodes']) })
  // 声明 bad：知识实例、影响分析、请求体、JSON 编解码、后端接口客户端
  const bad = await api('/impact/analyze', { method: 'POST', body: JSON.stringify({ targetType: 'instance', targetId: 99999999, depth: 2 }) })
  // 处理状态、请求体、JSON 编解码
  log('IMPACT_BAD_TARGET', { status: bad.status, body: JSON.stringify(bad.data).slice(0, 300) })
}
// 声明 preview：领域来源集合、请求体、JSON 编解码、后端接口客户端
const preview = await api('/subsets/preview', { method: 'POST', body: JSON.stringify({ domains: [], maxClearance: 3 }) })
// 处理状态
log('SUBSET_PREVIEW', { status: preview.status, ms: preview.ms, data: preview.data?.data })
// 声明 subs：后端接口客户端
const subs = await api('/subsets')
// 处理状态、数组工具
log('SUBSET_LIST', { status: subs.status, count: Array.isArray(subs.data?.data) ? subs.data.data.length : null,
  // 处理JSON 编解码
  sample: JSON.stringify(subs.data?.data).slice(0, 500) })
// 声明 rep：上线验收、后端接口客户端
const rep = await api('/acceptance/report')
// 处理状态
log('ACCEPT_REPORT', { status: rep.status, ms: rep.ms, goNoGo: rep.data?.data?.goNoGo,
  // 处理总条数
  passed: rep.data?.data?.passed, total: rep.data?.data?.total,
  // 遍历处理：名称，逐项生成或校验结果
  checks: (rep.data?.data?.checks || []).map(c => brief(c, ['name', 'passed', 'detail'])) })
// 声明 stages：上线验收、后端接口客户端
const stages = await api('/acceptance/stages')
// 处理状态、数组工具
log('ACCEPT_STAGES', { status: stages.status, count: Array.isArray(stages.data?.data) ? stages.data.data.length : null,
  // 处理JSON 编解码
  sample: JSON.stringify(stages.data?.data).slice(0, 600) })
// 处理控制台输出
console.log('DONE')
