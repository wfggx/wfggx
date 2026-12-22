/** 52 视图：绑定 → 编辑校核 V8~V11 → 实例回写 → 还原（API 层，写入后立即清理） */
const API = 'http://127.0.0.1:8765/api/v1'
// 声明 login：请求头
const login = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  // 调用后端接口：请求体、JSON 编解码，获取或写入真实数据
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
// 声明 H：保存当前计算或界面状态
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
// 声明 r：函数要素、请求头、状态、请求体、后端接口客户端
async function api(p, opts = {}) { const r = await fetch(`${API}${p}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } }); return { status: r.status, body: await r.json() } }
// 声明 VIEW：保存当前计算或界面状态
const VIEW = 'SV-1', NODE = 'n1', OBJECT = 11
// 声明 detail0：知识实例、图谱、节点、后端接口客户端
const detail0 = await api(`/graph/node/instance/${OBJECT}`)
// 声明 orig：中文字段标签映射、请求体
const orig = detail0.body.data?.label
// 声明 binds0：后端接口客户端
const binds0 = await api(`/views/${VIEW}/bindings`)
// 声明 proj：后端接口客户端
const proj = await api(`/views/${VIEW}/projection`)
// 声明 node0：请求体
const node0 = (proj.body.data?.data?.nodes || []).find(n => n.id === NODE)
// 处理控制台输出、视图、节点、JSON 编解码
console.log('PRE', JSON.stringify({ view: VIEW, node: node0, origLabel: orig,
  // 处理请求体
  bindingsBefore: binds0.body.data?.bindings }))
// 声明 bound：保存当前计算或界面状态
let bound = false, saved = false
// 异常保护：try {，避免界面崩溃
try {
  // 声明 b：知识实例、请求体、JSON 编解码、后端接口客户端
  const b = await api(`/views/${VIEW}/bindings`, { method: 'POST', body: JSON.stringify({ nodeId: NODE, objectType: 'instance', objectId: OBJECT }) })
  // 处理状态
  bound = b.status === 200
  // 处理控制台输出、状态、请求体、JSON 编解码
  console.log('BIND', JSON.stringify({ status: b.status, body: b.body.data }))
  // 声明 temp：日期时间
  const temp = `走查视图回写_${Date.now().toString().slice(-6)}`
  // 声明 s：请求体、JSON 编解码、后端接口客户端
  const s = await api(`/views/${VIEW}/edits`, { method: 'POST', body: JSON.stringify({
    // 处理权威定义、英文标签、中文字段标签映射
    nodes: [{ nodeId: NODE, label: temp, labelEn: 'Walkthrough Temp', definition: '走查临时定义', x: 100, y: 100 }], edges: [] }) })
  // 处理状态
  saved = s.status === 200
  // 处理控制台输出、状态、编码、请求体、JSON 编解码
  console.log('VIEW_EDIT_SAVE', JSON.stringify({ status: s.status, code: s.body.code, message: s.body.message,
    // 处理校核验证、请求体
    validation: s.body.data?.validation, dataSync: s.body.data?.dataSync }))
  // 声明 d1：知识实例、图谱、节点、后端接口客户端
  const d1 = await api(`/graph/node/instance/${OBJECT}`)
  // 处理控制台输出、中文字段标签映射、请求体、JSON 编解码
  console.log('VERIFY_WRITEBACK', JSON.stringify({ label: d1.body.data?.label, ok: d1.body.data?.label === temp }))
  // 声明 back：请求体、JSON 编解码、后端接口客户端
  const back = await api(`/views/${VIEW}/edits`, { method: 'POST', body: JSON.stringify({
    // 处理权威定义、英文标签、中文字段标签映射
    nodes: [{ nodeId: NODE, label: orig, labelEn: '', definition: '', x: 100, y: 100 }], edges: [] }) })
  // 处理校核验证、控制台输出、状态、请求体、JSON 编解码
  console.log('RESTORE_EDIT', JSON.stringify({ status: back.status, validation: back.body.data?.validation }))
// 处理} finally {
} finally {
  // 条件分支：请求体、后端接口客户端，按判定结果选择执行路径
  if (saved) await api(`/views/${VIEW}/edits/reset`, { method: 'POST', body: '{}' })
  // 条件分支：if (bound) {，按判定结果选择执行路径
  if (bound) {
    // 声明 u：后端接口客户端
    const u = await api(`/views/${VIEW}/bindings/${NODE}`, { method: 'DELETE' })
    // 处理控制台输出、状态、请求体、JSON 编解码
    console.log('UNBIND', JSON.stringify({ status: u.status, body: u.body.data }))
  }
  // 声明 d2：知识实例、图谱、节点、后端接口客户端
  const d2 = await api(`/graph/node/instance/${OBJECT}`)
  // 声明 b2：后端接口客户端
  const b2 = await api(`/views/${VIEW}/bindings`)
  // 声明 e2：后端接口客户端
  const e2 = await api(`/views/${VIEW}/edits`)
  // 处理控制台输出、中文字段标签映射、请求体、JSON 编解码
  console.log('CLEANUP', JSON.stringify({ label: d2.body.data?.label, restored: d2.body.data?.label === orig,
    // 处理请求体
    bindings: b2.body.data?.bindings, edits: e2.body.data?.data || e2.body.data }))
}
