/**
 * M30 走查：①文档逐段对照 ②知识大脑按条令筛选 ③图谱聚焦/缩放/命中热区。
 * 运行：node scripts/m30-feature-check.mjs [baseUrl]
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
function log(...a) { console.log(...a) }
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

  // ===== ① 文档逐段对照 =====
  await page.goto(`${BASE}/documents`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(700)
  const docListHasTranslationCol = (await page.locator('th').allTextContents()).some(t => t.includes('译文'))
  const hasTransBadge = await page.locator('td .badge-ok', { hasText: '段' }).count()
  // 点开一个含译文的文档的第二列（译文列链接）
  const transLink = page.locator('td .badge-ok').filter({ hasText: '段' }).first()
  if (await transLink.count()) {
    await transLink.click()
    await page.waitForTimeout(700)
  }
  const cmpRows = await page.locator('.cmp-row').count()
  const cmpHead = await page.locator('.cmp-head').count()
  await page.screenshot({ path: path.join(outDir, 'm30-document-compare.png'), fullPage: true })
  log('DCOMPARE', JSON.stringify({ docListHasTranslationCol, hasTransBadge, cmpRows, cmpHead }))

  // 切到「逐段对照」页签再确认
  const cmpTab = page.getByRole('button', { name: /逐段对照/ })
  if (await cmpTab.count()) { await cmpTab.click(); await page.waitForTimeout(600) }
  const cmpRows2 = await page.locator('.cmp-row').count()
  const firstSrc = await page.locator('.cmp-row .cmp-src .cmp-text').first().textContent().catch(() => '')
  const firstTgt = await page.locator('.cmp-row .cmp-tgt textarea').first().inputValue().catch(() => '')
  await page.screenshot({ path: path.join(outDir, 'm30-document-compare-tab.png'), fullPage: true })
  log('DCOMPARE_TAB', JSON.stringify({ cmpRows2, firstSrc: (firstSrc || '').slice(0, 30), firstTgt: (firstTgt || '').slice(0, 30) }))

  // ===== ②③ 知识大脑 =====
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.sit-svg', { timeout: 15000 })
  await page.waitForTimeout(1200)

  const docButtons = await page.locator('.sit-left .sit-domains .sit-domain').allTextContents()
  const hasDocFilter = docButtons.some(t => /ATP|ADRP|全部条令/.test(t))
  log('DOC_FILTER', JSON.stringify({ count: docButtons.length, hasDocFilter, sample: docButtons.slice(-4) }))

  const initialNodes = await page.locator('.sit-node').count()
  const toolBtns = await page.locator('.sit-tool').count()
  const hitCircles = await page.locator('.sit-hit').count()
  log('GRAPH_BASE', JSON.stringify({ initialNodes, toolBtns, hitCircles }))

  // 点一个节点 → 聚焦 1 跳
  await page.locator('.sit-node').first().click({ force: true })
  await page.waitForTimeout(400)
  const hop1 = page.getByRole('button', { name: '1 跳' })
  if (await hop1.count()) { await hop1.click(); await page.waitForTimeout(400) }
  const focusNodes = await page.locator('.sit-node').count()
  log('FOCUS', JSON.stringify({ focusNodes, reduced: focusNodes < initialNodes }))

  // 复位聚焦
  const allBtn = page.getByTitle('显示全部节点')
  if (await allBtn.count()) { await allBtn.click(); await page.waitForTimeout(300) }

  // 缩放：工具栏放大 + 滚轮
  const zoomLabel = await page.locator('.sit-tool-zoom').textContent()
  const zoomIn = page.getByTitle('放大')
  if (await zoomIn.count()) { await zoomIn.click(); await page.waitForTimeout(200) }
  const zoomLabel2 = await page.locator('.sit-tool-zoom').textContent()
  const svg = page.locator('.sit-svg')
  const box = await svg.boundingBox()
  if (box) {
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    await page.mouse.wheel(0, -240)
    await page.waitForTimeout(200)
  }
  const zoomLabel3 = await page.locator('.sit-tool-zoom').textContent()
  log('ZOOM', JSON.stringify({ before: zoomLabel, afterBtn: zoomLabel2, afterWheel: zoomLabel3 }))

  // 复位视图
  const resetBtn = page.getByTitle('复位视图')
  if (await resetBtn.count()) { await resetBtn.click(); await page.waitForTimeout(200) }
  const transform = await page.locator('.sit-svg > g').first().getAttribute('transform')
  await page.screenshot({ path: path.join(outDir, 'm30-brain.png'), fullPage: true })
  log('RESET', JSON.stringify({ transform }))

  await browser.close()
  log('ERRORS', JSON.stringify(errors.slice(0, 20)))
  console.log('DONE')
} catch (e) {
  console.error('FAILED', e)
  await browser.close()
  process.exit(1)
}
