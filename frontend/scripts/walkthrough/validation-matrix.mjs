/** V1~V11 校核规则触发验证（除 V11 警告样本外均被拦截，不写库；V11 样本立即还原） */
const API = 'http://127.0.0.1:8765/api/v1'
const login = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
async function api(p, opts = {}) { const r = await fetch(`${API}${p}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } }); return { status: r.status, body: await r.json() } }
const cases = [
  ['V1', [{ nodeId: 'manual:v1a', x: 'bad', y: 10, label: 'A' }, { nodeId: 'manual:v1a', x: 1, y: 1, label: 'B' }], []],
  ['V3', [{ nodeId: 'manual:v3', x: 1, y: 1, label: 'A' }], [{ source: 'manual:v3', target: 'i:99999999' }]],
  ['V4', [{ nodeId: 'manual:v4', x: 1, y: 1, label: 'A', deleted: true }], [{ source: 'manual:v4', target: 'i:101' }]],
  ['V5', [{ nodeId: 'i:99999999', x: 1, y: 1, label: '不存在实例' }], []],
]
for (const [name, nodes, edges] of cases) {
  const r = await api('/graph/edits', { method: 'POST', body: JSON.stringify({ nodes, edges }) })
  const v = r.body.data?.violations || []
  console.log('CASE', JSON.stringify({ name, status: r.status, rules: [...new Set(v.map(x => x.rule))], messages: v.map(x => x.message_zh).slice(0, 3) }))
}
// V11：同版本同名实例属性不一致（warning），写入后立刻还原
const d0 = await api('/graph/node/instance/101')
const origEn = d0.body.data?.labelEn || d0.body.data?.label_en || ''
try {
  const r = await api('/graph/edits', { method: 'POST', body: JSON.stringify({
    nodes: [{ nodeId: 'i:101', x: 1, y: 1, label: '执行着陆区操作', labelEn: 'CUSTOM_EN_TEST' }], edges: [] }) })
  console.log('V11', JSON.stringify({ status: r.status, rules: [...new Set((r.body.data?.validation?.violations || []).map(x => x.rule))],
    violations: r.body.data?.validation?.violations?.slice(0, 4) }))
} finally {
  const back = await api('/graph/edits', { method: 'POST', body: JSON.stringify({
    nodes: [{ nodeId: 'i:101', x: 1, y: 1, label: '执行着陆区操作', labelEn: origEn }], edges: [] }) })
  await api('/graph/edits/reset', { method: 'POST', body: '{}' })
  const d1 = await api('/graph/node/instance/101')
  console.log('V11_RESTORE', JSON.stringify({ status: back.status, labelEn: d1.body.data?.labelEn || d1.body.data?.label_en, expected: origEn }))
}
