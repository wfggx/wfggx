/** M33 全功能真实数据走查：遍历全部 10 个页面，检查渲染与 JS 错误。 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('pageerror', e => errors.push(String(e)))
const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
fs.mkdirSync(outDir, { recursive: true })

const routes = ['/', '/acceptance', '/documents', '/terms', '/task-ontology',
                '/alignment', '/extraction', '/instances', '/impact', '/ops']
const result = {}

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  if (await page.locator('.demo-account').count()) {
    await page.locator('.demo-account').click()
  } else {
    await page.locator('input').first().fill('admin')
    await page.locator('input[type=password]').fill('Admin@12345')
  }
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'))

  for (const r of routes) {
    await page.goto(`${BASE}${r}`, { waitUntil: 'networkidle' })
    await page.waitForTimeout(350)
    result[r] = {
      title: (await page.locator('h1').first().innerText().catch(() => '')).slice(0, 40),
      rows: await page.locator('.data-table tbody tr').count(),
      cards: await page.locator('.stat-card, .kpi-card').count(),
      desc: await page.locator('.page-desc, .sit-stage-desc').count(),
      textLen: (await page.locator('body').innerText()).length,
    }
  }

  // 标准术语集页签专项核验
  await page.goto(`${BASE}/terms`, { waitUntil: 'networkidle' })
  await page.getByRole('button', { name: /标准术语集/ }).click()
  await page.waitForTimeout(700)
  const stdRows = await page.locator('.data-table tbody tr').count()
  const stdKpi = await page.locator('.stat-card, .kpi-card').allInnerTexts()
  await page.screenshot({ path: path.join(outDir, 'm33-standard-terms.png'), fullPage: true })

  // 知识大脑专项核验
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(800)
  const brainNodes = await page.locator('.sit-node, [data-node-id]').count()
  await page.screenshot({ path: path.join(outDir, 'm33-knowledge-brain.png'), fullPage: true })

  console.log('M33', JSON.stringify({
    routes: result, stdRows, stdKpi: stdKpi.slice(0, 8), brainNodes,
    errors: errors.slice(0, 8), errorCount: errors.length,
  }, null, 2))
} catch (e) {
  console.error('M33 FAILED', e)
  process.exitCode = 1
} finally {
  await browser.close()
}
