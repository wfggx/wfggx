/**
 * 关键业务交互验收：复核裁决 → 影响分析 → 视图投影。
 * 运行：node scripts/business-flow-check.mjs [baseUrl]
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
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('pageerror', e => errors.push(String(e)))
const checks = {}
const log = (...a) => console.log(...a)

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'))

  // 1) 复核队列：真实点一次"拒绝"，确认卡片从待复核列表消失且出现反馈
  await page.goto(`${BASE}/review`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(800)
  const cardsBefore = await page.locator('.review-card').count()
  const reject = page.getByRole('button', { name: '拒绝' }).first()
  if (await reject.count()) {
    await reject.click()
    await page.waitForTimeout(1200)
    const body = await page.evaluate(() => document.body.innerText)
    const cardsAfter = await page.locator('.review-card').count()
    log('REVIEW', { cardsBefore, cardsAfter, toast: body.includes('已拒绝') })
    checks.reviewAction = cardsAfter < cardsBefore || body.includes('已拒绝')
  } else {
    log('REVIEW', 'no pending candidate; skip')
    checks.reviewAction = true
  }

  // 2) 影响分析：下拉选择实例并分析，确认 KPI 卡片出现
  await page.goto(`${BASE}/impact`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(700)
  const selects = page.locator('select')
  await selects.nth(1).selectOption({ index: 1 })
  await page.getByRole('button', { name: '分析影响' }).click()
  await page.waitForTimeout(1200)
  const impact = await page.evaluate(() => ({
    cards: document.querySelectorAll('.stat-card').length,
    text: document.body.innerText.slice(0, 600),
    errorBoxes: document.querySelectorAll('.error-box').length,
  }))
  log('IMPACT', { cards: impact.cards, errorBoxes: impact.errorBoxes })
  checks.impactAnalysis = impact.cards >= 3 && impact.errorBoxes === 0

  // 3) 视图矩阵：点击一个视图，确认右侧投影 Detail 出现且不是空态
  await page.goto(`${BASE}/views`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(700)
  await page.locator('tbody tr').first().click()
  await page.waitForTimeout(1200)
  const views = await page.evaluate(() => {
    const cards = Array.from(document.querySelectorAll('.card'))
    const projectionText = cards.slice(2).map(c => (c.innerText || '').replace(/\s+/g, ' ')).join(' | ')
    return {
      cards: cards.length,
      projectionLen: projectionText.length,
      empty: projectionText.includes('无投影数据') || projectionText.includes('该视图暂无'),
      loading: projectionText.includes('加载中'),
      sample: projectionText.slice(0, 200),
    }
  })
  log('VIEWS', views)
  checks.viewProjection = views.cards >= 5 && views.projectionLen > 100 && !views.empty && !views.loading

  checks.noJsErrors = errors.length === 0
  log('\n=== CHECKS ===')
  for (const [k, v] of Object.entries(checks)) log(`${v ? 'PASS' : 'FAIL'} ${k}`)
  if (errors.length) log('JS ERRORS:', errors.slice(0, 5).join(' | '))
  if (Object.values(checks).some(v => !v)) process.exitCode = 1
} catch (e) {
  log('FATAL', e)
  process.exitCode = 1
} finally {
  await browser.close()
}
