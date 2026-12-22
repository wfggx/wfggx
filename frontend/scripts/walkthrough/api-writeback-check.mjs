/** 最小载荷验证后端「校核→实例回写→还原」链路（写入后立即还原） */
const API = 'http://127.0.0.1:8765/api/v1'
// 声明 login：请求头
const login = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  // 调用后端接口：请求体、JSON 编解码，获取或写入真实数据
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
// 声明 H：保存当前计算或界面状态
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
// 声明 r：函数要素、请求头、状态、请求体、后端接口客户端
async function api(p, opts = {}) { const r = await fetch(`${API}${p}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } }); return { status: r.status, body: await r.json() } }
// 声明 ID：保存当前计算或界面状态
const ID = 11
// 声明 before：知识实例、图谱、节点、后端接口客户端
const before = await api(`/graph/node/instance/${ID}`)
// 声明 orig：中文字段标签映射、请求体
const orig = before.body.data?.label
// 处理控制台输出、状态、中文字段标签映射、JSON 编解码
console.log('BEFORE', JSON.stringify({ label: orig, status: before.status }))
// 声明 temp：日期时间
const temp = `走查API回写_${Date.now().toString().slice(-6)}`
// 异常保护：try {，避免界面崩溃
try {
  // 声明 save：图谱、请求体、JSON 编解码、后端接口客户端
  const save = await api('/graph/edits', { method: 'POST', body: JSON.stringify({
    // 处理知识实例、中文字段标签映射
    nodes: [{ nodeId: `i:${ID}`, label: temp, kind: 'instance', x: 120, y: 120 }], edges: [] }) })
  // 处理控制台输出、状态、编码、请求体、JSON 编解码
  console.log('SAVE_MIN', JSON.stringify({ status: save.status, code: save.body.code,
    // 处理校核验证、请求体
    validation: save.body.data?.validation, nodesWritten: save.body.data?.dataSync?.nodesWritten,
    // 处理请求体
    errors: save.body.data?.dataSync?.errors }))
  // 声明 after：知识实例、图谱、节点、后端接口客户端
  const after = await api(`/graph/node/instance/${ID}`)
  // 处理控制台输出、中文字段标签映射、请求体、JSON 编解码
  console.log('AFTER', JSON.stringify({ label: after.body.data?.label, ok: after.body.data?.label === temp }))
// 处理} finally {
} finally {
  // 声明 恢复：恢复、图谱、请求体、JSON 编解码、后端接口客户端
  const restore = await api('/graph/edits', { method: 'POST', body: JSON.stringify({
    // 处理知识实例、中文字段标签映射
    nodes: [{ nodeId: `i:${ID}`, label: orig, kind: 'instance', x: 120, y: 120 }], edges: [] }) })
  // 声明 reset：图谱、请求体、后端接口客户端
  const reset = await api('/graph/edits/reset', { method: 'POST', body: '{}' })
  // 声明 final：知识实例、图谱、节点、后端接口客户端
  const final = await api(`/graph/node/instance/${ID}`)
  // 声明 edits：图谱、后端接口客户端
  const edits = await api('/graph/edits')
  // 处理恢复、控制台输出、状态、JSON 编解码
  console.log('RESTORE', JSON.stringify({ saveStatus: restore.status, resetStatus: reset.status,
    // 处理中文字段标签映射、请求体
    label: final.body.data?.label, restored: final.body.data?.label === orig, edits: edits.body.data?.data }))
}
