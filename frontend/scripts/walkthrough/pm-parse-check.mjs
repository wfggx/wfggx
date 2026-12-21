/** 文档解析按钮验证：下游数据已存在时后端应跳过重解析，UI 应展示真实结果。 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = 'http://127.0.0.1:5173'
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const SHOTS = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-process')
const OUT = path.join(SCRIPT_DIR, 'pm-parse-results.json')

const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
const page = await ctx.newPage()
const parseResponses = []
page.on('response', async r => {
  if (r.url().includes('/structure/parse')) {
    try { parseResponses.push({ status: r.status(), body: await r.json() }) } catch { /* ignore */ }
  }
})
const result = {}
try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'))
  await page.goto(`${BASE}/documents`, { waitUntil: 'networkidle' })
  await page.waitForSelector('table.data-table tbody tr')
  const row = page.locator('table.data-table tbody tr').filter({ hasText: 'ADRP 1-03' }).first()
  await row.getByRole('button', { name: /解析/ }).click()
  await page.waitForTimeout(1200)
  result.toast = (await page.locator('.toast').textContent())?.trim() || ''
  result.responses = parseResponses
  await page.screenshot({ path: path.join(SHOTS, '14-documents-parse-toast.png'), fullPage: true })
} catch (e) {
  result.error = String(e)
} finally {
  fs.writeFileSync(OUT, JSON.stringify(result, null, 2), 'utf-8')
  console.log(JSON.stringify(result, null, 2))
  await browser.close()
}
