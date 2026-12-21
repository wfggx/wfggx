/** 知识大脑节点编辑→校核→实例回写闭环验证（写入后完整还原） */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
const BASE = 'http://127.0.0.1:5173'
const API = 'http://127.0.0.1:8765/api/v1'
const OUT = path.resolve('../.e2e-shots/walkthrough-application')
fs.mkdirSync(OUT, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const login = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
async function api(p, opts = {}) { const r = await fetch(`${API}${p}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } }); return r.json() }
const log = (k, v) => console.log(k, JSON.stringify(v))
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
const ctx = await browser.newContext({ viewport: { width: 1680, height: 1050 } })
const page = await ctx.newPage()
const errors = [], toasts = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('pageerror', e => errors.push(String(e)))
let graphResp = null, saveResp = null
page.on('response', async r => {
  if (/\/api\/v1\/graph\?/.test(r.url())) { try { graphResp = await r.json() } catch {} }
  if (/\/api\/v1\/graph\/edits$/.test(r.url()) && r.request().method() === 'POST') { try { saveResp = await r.json() } catch {} }
})
try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click(); await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.sit-svg'); await page.waitForTimeout(900)
  const nodes = graphResp?.data?.nodes || []
  const cloud = page.locator('.sit-cloud-item')
  const label = await cloud.nth(1).getAttribute('title') // 避开第 1 个可能被其他走查修改
  const target = nodes.find(n => n.kind === 'instance' && n.label === label) || nodes.find(n => n.kind === 'instance')
  if (!target) throw new Error('未找到实例节点')
  const refId = target.refId
  const beforeDetail = await api(`/graph/node/instance/${refId}`)
  const beforeLabel = beforeDetail.data?.label || beforeDetail.data?.node?.label || target.label
  log('TARGET', { nodeId: target.id, label: target.label, refId, beforeLabel,
    detailKeys: Object.keys(beforeDetail.data || {}).slice(0, 12) })

  await page.getByRole('button', { name: '编辑图谱' }).click()
  await page.locator('.sit-cloud-item', { hasText: label.slice(0, 8) }).first().click()
  await page.waitForTimeout(300)
  const renameInput = page.locator('.node-edit-panel .field').filter({ has: page.locator('label', { hasText: '重命名' }) }).locator('input')
  const tempLabel = `走查回写_${Date.now().toString().slice(-6)}`
  await renameInput.fill(tempLabel)
  await page.waitForTimeout(200)
  await page.screenshot({ path: path.join(OUT, 'edit-01-panel.png'), fullPage: true })
  await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
  await page.waitForTimeout(900)
  const saveData = saveResp?.data || {}
  const written = (saveData.dataSync?.nodesWritten || []).find(w => w.nodeId === target.id)
  log('SAVE_RENAME', { saveRespStatus: saveResp?.code, validation: saveData.validation,
    nodesWritten: saveData.dataSync?.nodesWritten?.length,
    ourNodeWritten: written || null, edgesWritten: saveData.dataSync?.edgesWritten?.length,
    errors: saveData.dataSync?.errors?.slice(0, 3),
    toast: (await page.locator('.toast, [class*=toast]').allTextContents()).slice(0, 3) })
  const afterDetail = await api(`/graph/node/instance/${refId}`)
  const afterLabel = afterDetail.data?.label || afterDetail.data?.node?.label
  log('VERIFY_WRITEBACK', { beforeLabel, tempLabel, afterLabel, ok: afterLabel === tempLabel })
  await page.screenshot({ path: path.join(OUT, 'edit-02-after-save.png'), fullPage: true })

  // 恢复名称
  await renameInput.fill(beforeLabel)
  await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
  await page.waitForTimeout(800)
  const restored = await api(`/graph/node/instance/${refId}`)
  log('RESTORE_LABEL', { label: restored.data?.label || restored.data?.node?.label, ok: (restored.data?.label || restored.data?.node?.label) === beforeLabel })

  // 手工关系增删验证（两端均为实例节点时可回写）
  const sels = page.locator('.node-edit-panel select')
  const optionVals = await sels.first().locator('option').evaluateAll(os => os.map(o => o.value).filter(Boolean))
  const instIds = nodes.filter(n => n.kind === 'instance').map(n => n.id)
  const pair = instIds.slice(0, 2)
  if (pair.length === 2 && optionVals.includes(pair[0]) && optionVals.includes(pair[1])) {
    await sels.nth(0).selectOption(pair[0]); await sels.nth(1).selectOption(pair[1])
    await page.locator('.node-edit-panel').getByRole('button', { name: '添加关系' }).click()
    await page.waitForTimeout(200)
    await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
    await page.waitForTimeout(800)
    const edgeData = saveResp?.data || {}
    log('SAVE_EDGE_ADD', { validation: edgeData.validation,
      edgesWritten: (edgeData.dataSync?.edgesWritten || []).filter(e => e.source === Number(pair[0].split(':')[1]) && e.target === Number(pair[1].split(':')[1])),
      totalEdgesWritten: edgeData.dataSync?.edgesWritten?.length })
    const del = page.locator('.node-edit-links .badge').filter({ hasText: '→' }).first().locator('button')
    if (await del.count()) { await del.click(); await page.waitForTimeout(150) }
    await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
    await page.waitForTimeout(800)
    log('SAVE_EDGE_REMOVE', { validation: saveResp?.data?.validation,
      deletedWritten: (saveResp?.data?.dataSync?.edgesWritten || []).filter(e => e.deleted).length })
  }
  // 清理编辑层，恢复默认布局
  await page.locator('.node-edit-panel').getByRole('button', { name: '恢复默认' }).click()
  await page.waitForTimeout(700)
  const finalEdits = await api('/graph/edits')
  const finalDetail = await api(`/graph/node/instance/${refId}`)
  log('CLEANUP', { edits: finalEdits.data?.data, labelRestored: finalDetail.data?.label || finalDetail.data?.node?.label })
  log('ERRORS', errors.slice(0, 20))
  console.log('DONE')
} catch (e) {
  console.error('FAILED', e)
  log('ERRORS', errors.slice(0, 20))
  process.exitCode = 1
} finally { await browser.close() }
