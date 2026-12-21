/** 影响分析 / 上线验收 页面真实数据走查 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
const BASE = 'http://127.0.0.1:5173'
const OUT = path.resolve('../.e2e-shots/walkthrough-application')
fs.mkdirSync(OUT, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
const page = await browser.newPage({ viewport: { width: 1680, height: 1050 } })
const errors = [], bad = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('pageerror', e => errors.push(String(e)))
page.on('response', r => { if (r.status() >= 400) bad.push(`${r.status()} ${r.url().replace(BASE, '')}`) })
const log = (k, v) => console.log(k, JSON.stringify(v))
try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click(); await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // ===== 影响分析 =====
  const t0 = Date.now()
  await page.goto(`${BASE}/impact`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(700)
  const selects = page.locator('.card select')
  log('IMPACT_INIT', { ms: Date.now() - t0, selects: await selects.count(),
    firstOptions: await selects.nth(1).locator('option').count(),
    text: (await page.locator('body').innerText()).slice(0, 700) })
  await page.screenshot({ path: path.join(OUT, 'impact-01-initial.png'), fullPage: true })

  await selects.nth(1).selectOption({ index: 1 })
  await page.getByRole('button', { name: '分析影响' }).click()
  await page.waitForTimeout(900)
  log('IMPACT_RESULT', { kpis: await page.locator('.grid-kpi').innerText().catch(() => ''),
    badges: await page.locator('.badge-info').count(),
    rows: await page.locator('table.data-table tbody tr').count(),
    errorBox: await page.locator('.error-box').count(),
    text: (await page.locator('body').innerText()).slice(0, 1100) })
  await page.screenshot({ path: path.join(OUT, 'impact-02-result.png'), fullPage: true })

  // 错误提示：目标类型 node + 不存在编号
  await selects.nth(0).selectOption('node')
  await page.locator('.card input[type=number]').fill('99999999')
  await page.getByRole('button', { name: '分析影响' }).click()
  await page.waitForTimeout(700)
  log('IMPACT_ERROR', { errorBox: await page.locator('.error-box').count(),
    text: await page.locator('.error-box').innerText().catch(() => '') })

  // 知识包交付
  await page.getByRole('button', { name: '知识包交付' }).click()
  await page.waitForTimeout(700)
  log('SUBSET_PANEL', { text: (await page.locator('body').innerText()).slice(0, 1100),
    rows: await page.locator('table.data-table tbody tr').count(),
    empty: await page.locator('.empty-box, .empty-hint').allTextContents() })
  await page.getByRole('button', { name: '预览范围' }).click()
  await page.waitForTimeout(900)
  log('SUBSET_PREVIEW_UI', { text: (await page.locator('body').innerText()).slice(-900) })
  await page.screenshot({ path: path.join(OUT, 'impact-03-subsets.png'), fullPage: true })

  // ===== 上线验收 =====
  const t1 = Date.now()
  await page.goto(`${BASE}/acceptance`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(500)
  log('ACCEPTANCE', { ms: Date.now() - t1,
    text: (await page.locator('body').innerText()).slice(0, 1600),
    cards: await page.locator('.card').count(), rows: await page.locator('.spread').count() })
  await page.screenshot({ path: path.join(OUT, 'acceptance-01-report.png'), fullPage: true })

  log('ERRORS', errors.slice(0, 20)); log('BAD_RESPONSES', bad.slice(0, 20))
  console.log('DONE')
} catch (e) { console.error('FAILED', e); log('ERRORS', errors.slice(0, 20)); process.exitCode = 1 }
finally { await browser.close() }
