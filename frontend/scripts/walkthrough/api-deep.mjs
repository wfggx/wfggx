/** 深度 API 校验：全量图谱、子图跳数、52 视图投影、校核规则 V1~V11（仅用必失败载荷，不写库） */
const BASE = process.argv[2] || 'http://127.0.0.1:8765'
// 声明 login：请求头、后端接口客户端
const login = await fetch(`${BASE}/api/v1/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  // 调用后端接口：请求体、JSON 编解码，获取或写入真实数据
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
// 声明 H：保存当前计算或界面状态
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
// 定义处理逻辑：函数要素、后端接口客户端，封装可复用行为
async function api(path, opts = {}) {
  // 声明 t：请求头、日期时间、后端接口客户端
  const t = Date.now(); const r = await fetch(`${BASE}/api/v1${path}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } })
  // 声明 txt：JSON 编解码
  const txt = await r.text(); let j; try { j = JSON.parse(txt) } catch { j = txt }
  // 返回状态、日期时间，交付给调用方或渲染层
  return { status: r.status, ms: Date.now() - t, data: j }
}
// 声明 log：控制台输出、JSON 编解码
const log = (k, v) => console.log(k, JSON.stringify(v))

// 全量（maxNodes 上限 1000）
for (const q of ['maxNodes=1000&showWeak=false', 'maxNodes=1000&showWeak=false&documentId=3', 'maxNodes=1000&showWeak=false&documentId=1']) {
  // 声明 r：图谱、后端接口客户端
  const r = await api(`/graph?${q}`); const d = r.data?.data || {}
  // 声明 inst：知识实例
  const inst = (d.nodes || []).filter(n => n.kind === 'instance')
  // 声明 byDoc：保存当前计算或界面状态
  const byDoc = inst.reduce((a, n) => (a[n.documentTitle || '?'] = (a[n.documentTitle || '?'] || 0) + 1, a), {})
  // 处理状态
  log('GRAPH_FULL', { q, status: r.status, ms: r.ms, nodes: d.nodes?.length, edges: d.edges?.length, stats: d.stats, byDoc })
}
// 子图跳数
const g = (await api('/graph?maxNodes=1000&showWeak=false')).data?.data || {}
// 声明 pick：知识实例
const pick = g.nodes?.filter(n => n.kind === 'instance' && (n.documentTitle || '').includes('ATP')).slice(0, 1)[0] || g.nodes?.find(n => n.kind === 'instance')
// 条件分支：if (pick) {，按判定结果选择执行路径
if (pick) {
  // 遍历处理：for (const hops of [1, 2, 3]) {，逐项生成或校验结果
  for (const hops of [1, 2, 3]) {
    // 声明 r：图谱、后端接口客户端
    const r = await api(`/graph/subgraph?nodeKey=${encodeURIComponent(pick.id)}&hops=${hops}&maxNodes=1000`)
    // 声明 d：保存当前计算或界面状态
    const d = r.data?.data || {}
    // 声明 ids：保存当前计算或界面状态
    const ids = new Set((d.nodes || []).map(n => n.id))
    // 声明 badEdges：保存当前计算或界面状态
    const badEdges = (d.edges || []).filter(e => !ids.has(e.source) || !ids.has(e.target)).length
    // 处理状态
    log('SUBGRAPH', { root: pick.id, hops, status: r.status, ms: r.ms, stats: d.stats,
      // 处理nodes: d.nodes?.length, edges: d.edges?.length, danglingEdges: b
      nodes: d.nodes?.length, edges: d.edges?.length, danglingEdges: badEdges })
  }
}
// 52 视图投影全量
const views = (await api('/views')).data?.data || []
// 声明 okN：保存当前计算或界面状态
let okN = 0, fail = [], emptyN = 0
// 声明 distribution：保存当前计算或界面状态
const distribution = {}
// 遍历处理：for (const v of views) {，逐项生成或校验结果
for (const v of views) {
  // 声明 r：编码、后端接口客户端
  const r = await api(`/views/${encodeURIComponent(v.code)}/projection`)
  // 声明 d：保存当前计算或界面状态
  const d = r.data?.data || {}
  // 处理distribution[d.presentation || d.mode || '?'] = (distribution[d.
  distribution[d.presentation || d.mode || '?'] = (distribution[d.presentation || d.mode || '?'] || 0) + 1
  // 条件分支：状态、编码、请求体、JSON 编解码，按判定结果选择执行路径
  if (r.status === 200) okN++; else fail.push({ code: v.code, status: r.status, body: JSON.stringify(r.data).slice(0, 120) })
  // 声明 serial：JSON 编解码
  const serial = JSON.stringify(d.data ?? d)
  // 条件分支：if (serial.length < 80) emptyN++，按判定结果选择执行路径
  if (serial.length < 80) emptyN++
}
// 处理总条数
log('PROJECTION_ALL', { total: views.length, ok: okN, fail, nearEmpty: emptyN, distribution })
// 校核规则：用必失败载荷验证拦截（不产生写入）
const badCases = [
  // 表达式/配置：中文字段标签映射、名称，绑定数据与事件
  { name: 'V1_V2_自环', nodes: [{ nodeId: 'manual:v1test', x: 10, y: 10, label: '校核测试节点' }], edges: [{ source: 'manual:v1test', target: 'manual:v1test' }] },
  // 表达式/配置：名称，绑定数据与事件
  { name: 'V6_手工节点无名称', nodes: [{ nodeId: 'manual:v6test', x: 10, y: 10 }], edges: [] },
  // 表达式/配置：中文字段标签映射、名称，绑定数据与事件
  { name: 'V10_未绑定节点', nodes: [{ nodeId: 'manual:v10test', x: 10, y: 10, label: '未绑定测试节点' }], edges: [] },
]
// 遍历处理：for (const c of badCases) {，逐项生成或校验结果
for (const c of badCases) {
  // 声明 r：图谱、请求体、JSON 编解码、后端接口客户端
  const r = await api('/graph/edits', { method: 'POST', body: JSON.stringify(c) })
  // 处理状态、名称、请求体、JSON 编解码
  log('VALIDATION', { case: c.name, status: r.status, body: JSON.stringify(r.data).slice(0, 500) })
}
// 读取编辑层确认未被写入
const after = await api('/graph/edits')
// 处理状态、请求体、JSON 编解码
log('EDITS_AFTER_INVALID', { status: after.status, body: JSON.stringify(after.data?.data).slice(0, 300) })
// 处理控制台输出
console.log('DONE')
