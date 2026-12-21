/** 补测：候选确认、实例归属真实回写、重复决策、证据计数。 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
const SHOT_DIR = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-governance')
fs.mkdirSync(SHOT_DIR, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const browser = await chromium.launch({ headless: true, ...(fs.existsSync(CHROME) ? { executablePath: CHROME } : {}) })
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
const page = await ctx.newPage()
const logs = { checks: [], responses: [], errors: [] }
page.on('console', m => { if (m.type() === 'error') logs.errors.push(m.text()) })
page.on('pageerror', e => logs.errors.push(String(e)))
page.on('response', async r => {
  if (r.url().includes('/api/v1/') && (r.request().method() !== 'GET')) {
    let body = null
    try { body = await r.json() } catch { /* ignore */ }
    logs.responses.push({ url: r.url(), method: r.request().method(), status: r.status(), body })
  }
})
const log = (name, payload) => { logs.checks.push({ name, payload }); console.log(name, JSON.stringify(payload)) }
const api = (pathname, method = 'GET', body) => page.evaluate(async ({ pathname, method, body }) => {
  const token = sessionStorage.getItem('dkg.access')
  const res = await fetch('/api/v1' + pathname, {
    method, headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  let env = null; try { env = await res.json() } catch { /* ignore */ }
  return { status: res.status, code: env?.code, data: env?.data, message: env?.message }
}, { pathname, method, body })
const toast = async () => {
  const t = page.locator('.toast').last()
  return await t.count() ? (await t.textContent() || '').trim() : ''
}
const shot = async n => { await page.screenshot({ path: path.join(SHOT_DIR, n + '.png'), fullPage: true }) }

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // ---- 术语候选修订 + 确认发布（先把每页条数设为 100，避免停留在第 2 页） ----
  await page.goto(`${BASE}/terms`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.pager select')
  await page.locator('.pager select').first().selectOption('100')
  await page.waitForTimeout(400)
  await page.getByRole('button', { name: /待确认候选/ }).click()
  await page.waitForTimeout(500)
  const candRow = page.locator('.data-table tbody tr').filter({ hasText: 'capability' }).first()
  log('CANDIDATE_ROW', { count: await candRow.count(), pager: await page.locator('.pager').first().innerText() })
  if (await candRow.count()) {
    await candRow.getByRole('button', { name: /修订/ }).click()
    const card = page.locator('.card').filter({ hasText: '修订候选' }).last()
    const ins = card.locator('input.input')
    await ins.nth(0).fill('能力')
    await ins.nth(1).fill('capability')
    await ins.nth(2).fill('Capability')
    await ins.nth(3).fill('候选术语人工修订后确认')
    await card.getByRole('button', { name: '保存修订' }).click()
    await page.waitForTimeout(600)
    log('CANDIDATE_EDIT', { toast: await toast(), api: await api('/terms?workflowStatus=candidate&page=1&limit=10') })
    await shot('terms-candidate-edit-followup')
    const row2 = page.locator('.data-table tbody tr').filter({ hasText: '能力' }).first()
    await row2.getByRole('button', { name: /确认发布/ }).click()
    await page.waitForTimeout(700)
    log('CANDIDATE_CONFIRM', { toast: await toast(), api: await api('/terms?search=%E8%83%BD%E5%8A%9B&page=1&limit=10') })
    await shot('terms-candidate-confirm-followup')
  }

  // ---- 实例归属真实回写：新增 Rule / 1.1.2 / CV-1 ----
  await page.goto(`${BASE}/instances`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.data-table tbody tr')
  const before = await api('/instances/1')
  await page.locator('.data-table tbody tr').first().getByRole('button', { name: /修订/ }).click()
  await page.getByRole('button', { name: '人工修订归属' }).click()
  const card = page.locator('.card').filter({ hasText: '人工修订' }).last()
  const ins = card.locator('input.input')
  await ins.nth(0).fill(before.data.label)
  await ins.nth(1).fill((before.data.labelEn || '') + ' [E2E2]')
  await ins.nth(2).fill([...(before.data.domains || []), 'Rule'].join(','))
  await ins.nth(3).fill([...(before.data.tasks || []), '1.1.2'].join(','))
  await ins.nth(4).fill([...(before.data.views || []), 'CV-1'].join(','))
  await card.getByRole('button', { name: '保存修订' }).click()
  await page.waitForTimeout(700)
  const after = await api('/instances/1')
  log('INSTANCE_EDIT_RELATIONS', { before: before.data, after: after.data, toast: await toast() })
  await shot('instances-edit-relations-followup')

  // ---- 证据计数不一致核查（#51） ----
  await page.locator('input[placeholder="搜索标签…"]').fill('第1.1条执行战术单位动员')
  await page.waitForTimeout(500)
  const rows = page.locator('.data-table tbody tr')
  await (await rows.count() >= 2 ? rows.nth(1) : rows.first()).locator('a').click()
  await page.waitForTimeout(500)
  const evidenceUi = await page.evaluate(() => {
    const heads = [...document.querySelectorAll('.card-title')].map(e => e.innerText.replace(/\s+/g, ' ').trim())
    return {
      evidenceHead: heads.find(t => t.includes('证据锚点')) || '',
      evidenceItems: document.querySelectorAll('.evidence-item').length,
      sourceDims: [...document.querySelectorAll('.src-group-title')].map(e => e.innerText.replace(/\s+/g, ' ').trim()),
      nullLiteralInBody: /\bnull\b/i.test(document.body.innerText || ''),
    }
  })
  const evidenceApi = await api('/instances/51/evidence')
  log('EVIDENCE_COUNT_CHECK', { ui: evidenceUi, api: { status: evidenceApi.status, len: evidenceApi.data?.length, first: evidenceApi.data?.[0] } })
  await shot('instances-evidence-count-followup')

  // ---- 重复候选：扫描 + 单项忽略，记录网络响应 ----
  await page.getByRole('button', { name: /冲突与重复/ }).click()
  await page.waitForTimeout(500)
  const dupBefore = await api('/instances/duplicates?page=1&limit=100')
  const scanRespP = page.waitForResponse(r => r.url().includes('/instances/duplicates/scan'), { timeout: 10000 }).catch(() => null)
  await page.getByRole('button', { name: /重新扫描/ }).click()
  const scanResp = await scanRespP
  await page.waitForTimeout(600)
  const dupAfter = await api('/instances/duplicates?page=1&limit=100')
  log('DUPLICATE_SCAN', {
    toast: await toast(),
    response: scanResp ? { status: scanResp.status(), body: await scanResp.json().catch(() => null) } : null,
    beforeTotal: dupBefore.data?.total, afterTotal: dupAfter.data?.total,
  })
  await shot('instances-duplicates-scan-followup')

  const dupRow = page.locator('.data-table tbody tr').filter({ has: page.getByRole('button', { name: '忽略' }) }).first()
  const dupText = await dupRow.count() ? (await dupRow.innerText()).replace(/\s+/g, ' ').slice(0, 200) : ''
  const decRespP = page.waitForResponse(r => r.url().includes('/instances/duplicates/') && r.url().includes('/decide'), { timeout: 10000 }).catch(() => null)
  if (await dupRow.count()) await dupRow.getByRole('button', { name: '忽略' }).click()
  const decResp = await decRespP
  await page.waitForTimeout(600)
  log('DUPLICATE_DECISION', {
    toast: await toast(), rowText: dupText,
    response: decResp ? { status: decResp.status(), body: await decResp.json().catch(() => null) } : null,
    api: await api('/instances/duplicates?page=1&limit=100'),
  })
  await shot('instances-duplicate-decision-followup')

  log('ERRORS', logs.errors.slice(0, 20))
} catch (e) {
  log('FATAL', { message: String(e), stack: String(e?.stack || '') })
  try { await shot('followup-fatal') } catch { /* ignore */ }
  process.exitCode = 1
} finally {
  fs.writeFileSync(path.join(SHOT_DIR, 'browser-followup-log.json'), JSON.stringify(logs, null, 2), 'utf8')
  await browser.close()
  console.log('DONE')
}
