/**
 * 任务领域本体页真实交互验收：搜索任务 → 查看详情 → 七要素覆盖核对。
 * 运行：node scripts/task-ontology-check.mjs [baseUrl]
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
const log = (...a) => console.log(...a)

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'))
  await page.goto(`${BASE}/task-ontology`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.data-table tbody tr')

  const initial = await page.evaluate(() => ({
    rows: document.querySelectorAll('.data-table tbody tr').length,
    cards: document.querySelectorAll('.card').length,
    text: (document.body.innerText || '').slice(0, 160).replace(/\s+/g, ' '),
  }))
  log('INITIAL', JSON.stringify(initial))

  // 搜索 ART 1.1.1
  const search = page.locator('input[placeholder="任务码或中英文名称"]')
  await search.fill('1.1.1')
  await page.waitForTimeout(900)
  const searched = await page.evaluate(() => ({
    rows: document.querySelectorAll('.data-table tbody tr').length,
    first: (document.querySelector('.data-table tbody tr')?.innerText || '').replace(/\s+/g, ' ').slice(0, 90),
  }))
  log('SEARCH', JSON.stringify(searched))

  // 点击首行查看详情
  await page.locator('.data-table tbody tr').first().click()
  await page.waitForTimeout(700)
  const detail = await page.evaluate(() => {
    const t = document.body.innerText || ''
    return {
      hasDetail: t.includes('任务详情 · ART'),
      hasElements: t.includes('期望七要素'),
      elementRows: document.querySelectorAll('.data-table tbody tr').length,
    }
  })
  log('DETAIL', JSON.stringify(detail))

  // 核对覆盖：默认勾选任务期望要素，应覆盖完整
  await page.getByRole('button', { name: '核对覆盖' }).click()
  await page.waitForTimeout(600)
  const checked = await page.evaluate(() => {
    const t = document.body.innerText || ''
    const all = t.match(/覆盖率\s*(\d+)%/g) || []
    const last = all[all.length - 1]
    const m = last ? last.match(/(\d+)%/) : null
    return { covered: t.includes('覆盖完整'), coverage: m ? Number(m[1]) : null, missing: t.includes('缺失要素：无') }
  })
  log('CHECK', JSON.stringify(checked))

  const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
  fs.mkdirSync(outDir, { recursive: true })
  await page.screenshot({ path: path.join(outDir, 'task-ontology.png'), fullPage: true })

  const checks = {
    taskListRendered: initial.rows >= 10 && initial.cards >= 6,
    searchWorks: searched.rows > 0 && searched.first.includes('1.1.1'),
    detailLoaded: detail.hasDetail && detail.hasElements,
    checkCoverage: checked.coverage === 100 && checked.covered && checked.missing,
    noJsErrors: errors.length === 0,
  }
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
