/** 捕获知识大脑保存校核失败的完整违规清单（保存被拒，未写库） */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
const BASE = 'http://127.0.0.1:5173'
const OUT = path.resolve('../.e2e-shots/walkthrough-application')
fs.mkdirSync(OUT, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
const page = await browser.newPage({ viewport: { width: 1680, height: 1050 } })
let reqBody = null, respBody = null
page.on('request', r => { if (/\/api\/v1\/graph\/edits$/.test(r.url()) && r.method() === 'POST') { try { reqBody = JSON.parse(r.postData()) } catch {} } })
page.on('response', async r => { if (/\/api\/v1\/graph\/edits$/.test(r.url()) && r.request().method() === 'POST') { try { respBody = await r.json() } catch {} } })
try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click(); await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' }); await page.waitForSelector('.sit-svg'); await page.waitForTimeout(800)
  await page.getByRole('button', { name: '编辑图谱' }).click()
  await page.locator('.sit-cloud-item').first().click()
  const input = page.locator('.node-edit-panel .field').filter({ has: page.locator('label', { hasText: '重命名' }) }).locator('input')
  await input.fill('校核失败探测_请勿保存')
  await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
  await page.waitForTimeout(900)
  const v = respBody?.data?.violations || []
  const byRule = v.reduce((a, x) => (a[x.rule] = (a[x.rule] || 0) + 1, a), {})
  const byMsg = v.reduce((a, x) => (a[x.message_zh] = (a[x.message_zh] || 0) + 1, a), {})
  console.log('RESP', JSON.stringify({ code: respBody?.code, message: respBody?.message, total: v.length, byRule,
    topMessages: Object.entries(byMsg).sort((a, b) => b[1] - a[1]).slice(0, 12), sample: v.slice(0, 12) }))
  console.log('REQ_SHAPE', JSON.stringify({ nodes: reqBody?.nodes?.length, edges: reqBody?.edges?.length,
    sampleNode: reqBody?.nodes?.[0], sampleEdge: reqBody?.edges?.[0],
    kinds: reqBody?.nodes?.reduce((a, n) => (a[n.kind] = (a[n.kind] || 0) + 1, a), {}) }))
  await page.screenshot({ path: path.join(OUT, 'edit-03-validation-report.png'), fullPage: true })
  const close = page.locator('button[title="关闭"]')
  if (await close.count()) await close.click()
  console.log('DONE')
} catch (e) { console.error('FAILED', e); process.exitCode = 1 } finally { await browser.close() }
