/** 最小载荷验证后端「校核→实例回写→还原」链路（写入后立即还原） */
const API = 'http://127.0.0.1:8765/api/v1'
const login = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
async function api(p, opts = {}) { const r = await fetch(`${API}${p}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } }); return { status: r.status, body: await r.json() } }
const ID = 11
const before = await api(`/graph/node/instance/${ID}`)
const orig = before.body.data?.label
console.log('BEFORE', JSON.stringify({ label: orig, status: before.status }))
const temp = `走查API回写_${Date.now().toString().slice(-6)}`
try {
  const save = await api('/graph/edits', { method: 'POST', body: JSON.stringify({
    nodes: [{ nodeId: `i:${ID}`, label: temp, kind: 'instance', x: 120, y: 120 }], edges: [] }) })
  console.log('SAVE_MIN', JSON.stringify({ status: save.status, code: save.body.code,
    validation: save.body.data?.validation, nodesWritten: save.body.data?.dataSync?.nodesWritten,
    errors: save.body.data?.dataSync?.errors }))
  const after = await api(`/graph/node/instance/${ID}`)
  console.log('AFTER', JSON.stringify({ label: after.body.data?.label, ok: after.body.data?.label === temp }))
} finally {
  const restore = await api('/graph/edits', { method: 'POST', body: JSON.stringify({
    nodes: [{ nodeId: `i:${ID}`, label: orig, kind: 'instance', x: 120, y: 120 }], edges: [] }) })
  const reset = await api('/graph/edits/reset', { method: 'POST', body: '{}' })
  const final = await api(`/graph/node/instance/${ID}`)
  const edits = await api('/graph/edits')
  console.log('RESTORE', JSON.stringify({ saveStatus: restore.status, resetStatus: reset.status,
    label: final.body.data?.label, restored: final.body.data?.label === orig, edits: edits.body.data?.data }))
}
