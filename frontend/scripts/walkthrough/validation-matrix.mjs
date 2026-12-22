/** V1~V11 校核规则触发验证（除 V11 警告样本外均被拦截，不写库；V11 样本立即还原） */
const API = 'http://127.0.0.1:8765/api/v1'
// 声明 login：请求头
const login = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  // 调用后端接口：请求体、JSON 编解码，获取或写入真实数据
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
// 声明 H：保存当前计算或界面状态
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
// 声明 r：函数要素、请求头、状态、请求体、后端接口客户端
async function api(p, opts = {}) { const r = await fetch(`${API}${p}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } }); return { status: r.status, body: await r.json() } }
// 声明 cases：保存当前计算或界面状态
const cases = [
  // 处理中文字段标签映射
  ['V1', [{ nodeId: 'manual:v1a', x: 'bad', y: 10, label: 'A' }, { nodeId: 'manual:v1a', x: 1, y: 1, label: 'B' }], []],
  // 处理中文字段标签映射
  ['V3', [{ nodeId: 'manual:v3', x: 1, y: 1, label: 'A' }], [{ source: 'manual:v3', target: 'i:99999999' }]],
  // 处理中文字段标签映射
  ['V4', [{ nodeId: 'manual:v4', x: 1, y: 1, label: 'A', deleted: true }], [{ source: 'manual:v4', target: 'i:101' }]],
  // 处理中文字段标签映射
  ['V5', [{ nodeId: 'i:99999999', x: 1, y: 1, label: '不存在实例' }], []],
]
// 组件状态：名称，状态变化触发界面重绘
for (const [name, nodes, edges] of cases) {
  // 声明 r：图谱、请求体、JSON 编解码、后端接口客户端
  const r = await api('/graph/edits', { method: 'POST', body: JSON.stringify({ nodes, edges }) })
  // 声明 v：校核违规项、请求体
  const v = r.body.data?.violations || []
  // 遍历处理：控制台输出、状态、名称、规则通道、JSON 编解码，逐项生成或校验结果
  console.log('CASE', JSON.stringify({ name, status: r.status, rules: [...new Set(v.map(x => x.rule))], messages: v.map(x => x.message_zh).slice(0, 3) }))
}
// V11：同版本同名实例属性不一致（warning），写入后立刻还原
const d0 = await api('/graph/node/instance/101')
// 声明 origEn：英文标签、请求体
const origEn = d0.body.data?.labelEn || d0.body.data?.label_en || ''
// 异常保护：try {，避免界面崩溃
try {
  // 声明 r：图谱、请求体、JSON 编解码、后端接口客户端
  const r = await api('/graph/edits', { method: 'POST', body: JSON.stringify({
    // 处理英文标签、中文字段标签映射
    nodes: [{ nodeId: 'i:101', x: 1, y: 1, label: '执行着陆区操作', labelEn: 'CUSTOM_EN_TEST' }], edges: [] }) })
  // 遍历处理：校核验证、校核违规项、控制台输出、状态、请求体，逐项生成或校验结果
  console.log('V11', JSON.stringify({ status: r.status, rules: [...new Set((r.body.data?.validation?.violations || []).map(x => x.rule))],
    // 处理校核验证、校核违规项、请求体
    violations: r.body.data?.validation?.violations?.slice(0, 4) }))
// 处理} finally {
} finally {
  // 声明 back：图谱、请求体、JSON 编解码、后端接口客户端
  const back = await api('/graph/edits', { method: 'POST', body: JSON.stringify({
    // 处理英文标签、中文字段标签映射
    nodes: [{ nodeId: 'i:101', x: 1, y: 1, label: '执行着陆区操作', labelEn: origEn }], edges: [] }) })
  // 调用后端接口：图谱、请求体、后端接口客户端，获取或写入真实数据
  await api('/graph/edits/reset', { method: 'POST', body: '{}' })
  // 声明 d1：知识实例、图谱、节点、后端接口客户端
  const d1 = await api('/graph/node/instance/101')
  // 处理英文标签、控制台输出、状态、请求体、JSON 编解码
  console.log('V11_RESTORE', JSON.stringify({ status: back.status, labelEn: d1.body.data?.labelEn || d1.body.data?.label_en, expected: origEn }))
}
