import { chromium } from 'playwright'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '.e2e-shots', 'walkthrough-platform')
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } })
await page.goto('http://127.0.0.1:5173/login', { waitUntil: 'networkidle' })
await page.locator('.demo-account').click()
await page.locator('button[type=submit]').click()
await page.waitForURL(url => !url.pathname.includes('/login'))
await page.goto('http://127.0.0.1:5173/ops', { waitUntil: 'networkidle' })
await page.waitForTimeout(900)
for (const tabName of ['备份', '快照', '审计日志']) {
  await page.locator('.tab', { hasText: tabName }).first().click()
  await page.waitForTimeout(600)
  const stateBox = await page.locator('.state-box').count()
  const stateText = await page.locator('.state-box').textContent().catch(() => '')
  const rows = await page.locator('.data-table tbody tr').count()
  console.log(JSON.stringify({ tab: tabName, stateBox, stateText: (stateText || '').trim(), rows }))
}
await browser.close()
