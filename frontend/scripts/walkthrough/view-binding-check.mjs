/** 52 视图：绑定 → 编辑校核 V8~V11 → 实例回写 → 还原（API 层，写入后立即清理） */
const API = 'http://127.0.0.1:8765/api/v1'
const login = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
async function api(p, opts = {}) { const r = await fetch(`${API}${p}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } }); return { status: r.status, body: await r.json() } }
const VIEW = 'SV-1', NODE = 'n1', OBJECT = 11
const detail0 = await api(`/graph/node/instance/${OBJECT}`)
const orig = detail0.body.data?.label
const binds0 = await api(`/views/${VIEW}/bindings`)
const proj = await api(`/views/${VIEW}/projection`)
const node0 = (proj.body.data?.data?.nodes || []).find(n => n.id === NODE)
console.log('PRE', JSON.stringify({ view: VIEW, node: node0, origLabel: orig,
  bindingsBefore: binds0.body.data?.bindings }))
let bound = false, saved = false
try {
  const b = await api(`/views/${VIEW}/bindings`, { method: 'POST', body: JSON.stringify({ nodeId: NODE, objectType: 'instance', objectId: OBJECT }) })
  bound = b.status === 200
  console.log('BIND', JSON.stringify({ status: b.status, body: b.body.data }))
  const temp = `走查视图回写_${Date.now().toString().slice(-6)}`
  const s = await api(`/views/${VIEW}/edits`, { method: 'POST', body: JSON.stringify({
    nodes: [{ nodeId: NODE, label: temp, labelEn: 'Walkthrough Temp', definition: '走查临时定义', x: 100, y: 100 }], edges: [] }) })
  saved = s.status === 200
  console.log('VIEW_EDIT_SAVE', JSON.stringify({ status: s.status, code: s.body.code, message: s.body.message,
    validation: s.body.data?.validation, dataSync: s.body.data?.dataSync }))
  const d1 = await api(`/graph/node/instance/${OBJECT}`)
  console.log('VERIFY_WRITEBACK', JSON.stringify({ label: d1.body.data?.label, ok: d1.body.data?.label === temp }))
  const back = await api(`/views/${VIEW}/edits`, { method: 'POST', body: JSON.stringify({
    nodes: [{ nodeId: NODE, label: orig, labelEn: '', definition: '', x: 100, y: 100 }], edges: [] }) })
  console.log('RESTORE_EDIT', JSON.stringify({ status: back.status, validation: back.body.data?.validation }))
} finally {
  if (saved) await api(`/views/${VIEW}/edits/reset`, { method: 'POST', body: '{}' })
  if (bound) {
    const u = await api(`/views/${VIEW}/bindings/${NODE}`, { method: 'DELETE' })
    console.log('UNBIND', JSON.stringify({ status: u.status, body: u.body.data }))
  }
  const d2 = await api(`/graph/node/instance/${OBJECT}`)
  const b2 = await api(`/views/${VIEW}/bindings`)
  const e2 = await api(`/views/${VIEW}/edits`)
  console.log('CLEANUP', JSON.stringify({ label: d2.body.data?.label, restored: d2.body.data?.label === orig,
    bindings: b2.body.data?.bindings, edits: e2.body.data?.data || e2.body.data }))
}
