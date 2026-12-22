/**
 * M32 走查：标准术语集（六类要素 + DM2 绑定）与功能名称去小字。
 * 运行：node scripts/m32-standard-term-check.mjs [baseUrl]
 */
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

  await page.goto(`${BASE}/terms`, { waitUntil: 'networkidle' })
  await page.getByRole('button', { name: /标准术语集/ }).click()
  await page.waitForTimeout(900)
  const kpiLabels = await page.locator('.stat-card .stat-label, .stat-card .text-sm').allTextContents()
  const rows = await page.locator('.data-table tbody tr').count()
  const firstRow = rows ? await page.locator('.data-table tbody tr').first().innerText() : ''
  const typeFilter = await page.locator('select').count()
  await page.screenshot({ path: path.join(outDir, 'm32-standard-terms.png'), fullPage: true })

  const descCounts = {}
  for (const route of ['/terms', '/documents', '/task-ontology', '/', '/views', '/graph']) {
    await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle' })
    await page.waitForTimeout(250)
    descCounts[route] = await page.locator('.page-desc').count()
  }

  console.log('M32', JSON.stringify({
    kpiLabels: kpiLabels.slice(0, 9), rows, firstRow: firstRow.slice(0, 140),
    typeFilter, descCounts, errors: errors.slice(0, 5),
  }))
} catch (e) {
  console.error('M32 FAILED', e)
  process.exitCode = 1
} finally {
  await browser.close()
}
