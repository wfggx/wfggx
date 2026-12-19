/**
 * M15 验收：术语对齐内容、力导向布局、视图节点编辑与流程动态流转。
 * 运行：node scripts/m15-enhancements-check.mjs [baseUrl]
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

function pass(name, ok, detail = '') {
  checks[name] = Boolean(ok)
  log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' :: ' + detail : ''}`)
}

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // ---------- 1. 术语对齐 ----------
  await page.goto(`${BASE}/alignment`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('select')
  const docSelect = page.locator('select').first()
  // 稳健选择：优先选有对齐数据的条令文档（ADRP/ATP），避免依赖固定索引
  const opts = await docSelect.locator('option').evaluateAll(
    els => els.map((e, i) => ({ i, value: e.value, text: e.textContent || '' })))
  const target = opts.find(o => /ADRP|ATP|机动|斯特赖克/.test(o.text)) || opts.find(o => o.i > 0) || opts[0]
  if (target) await docSelect.selectOption(target.value)
  await page.waitForSelector('table.data-table tbody tr', { timeout: 15000 })
  await page.waitForTimeout(700)
  const align = await page.evaluate(() => {
    const row = document.querySelector('.data-table tbody tr')
    const cells = row ? Array.from(row.querySelectorAll('td')).map(td => td.innerText.trim()) : []
    return {
      rows: document.querySelectorAll('.data-table tbody tr').length,
      surface: cells[1] || '', candidate: cells[2] || '',
      pager: (document.querySelector('.pager')?.innerText || '').replace(/\s+/g, ' '),
    }
  })
  log('ALIGN', JSON.stringify(align))
  pass('alignmentSurfaceFilled', align.rows > 0 && align.surface !== '' && align.surface !== '—', align.surface)
  pass('alignmentCandidateFilled', align.candidate !== '' && align.candidate !== '—', align.candidate)
  pass('alignmentPagination', align.pager.includes('共') && align.pager.includes('页'), align.pager.slice(0, 40))

  // ---------- 2. 力导向布局 ----------
  await page.goto(`${BASE}/graph`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.graph-wrap svg circle')
  await page.waitForTimeout(600)
  const circle = page.locator('.graph-wrap svg circle').first()
  const before = await circle.getAttribute('cx')
  const graphCard = page.locator('.card').filter({ hasText: '展示样式与链路裁剪' })
  await graphCard.locator('select').nth(0).selectOption('force')
  await page.waitForTimeout(1000)
  const after = await circle.getAttribute('cx')
  pass('forceLayoutApplied', before !== after, `cx ${before} -> ${after}`)
  const forceOption = await graphCard.locator('select').nth(0).locator('option').allTextContents()
  pass('forceOptionVisible', forceOption.some(t => t.includes('力导向')), forceOption.join('/'))

  // ---------- 3a. 流程类视图动态流转（OV-6c 现为标准序列图）----------
  await page.goto(`${BASE}/views`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('table.data-table tbody tr')
  await page.getByText('OV-6c', { exact: true }).first().click()
  await page.waitForTimeout(600)

  const flowBtn = page.getByRole('button', { name: '播放流转' })
  pass('flowControlVisible', await flowBtn.isVisible())
  const stepBadge = page.locator('.badge').filter({ hasText: /步骤\s*\d+\/\d+/ })
  const stepBefore = await stepBadge.first().innerText()
  await flowBtn.click()
  await page.waitForTimeout(1600)
  const stepAfter = await stepBadge.first().innerText()
  pass('flowAnimates', stepBefore !== stepAfter, `${stepBefore} -> ${stepAfter}`)
  await page.getByRole('button', { name: '暂停' }).click()

  // ---------- 3b. 视图节点编辑（用关联关系图 SV-1，具备可拖动 circle 节点）----------
  await page.getByText('SV-1', { exact: true }).first().click()
  await page.waitForSelector('.card svg circle')
  await page.waitForTimeout(600)
  await page.getByRole('button', { name: '编辑节点关系' }).click()
  const pSvg = page.locator('.card svg').filter({ has: page.locator('circle') }).first()
  await pSvg.scrollIntoViewIfNeeded()
  const pCircle = pSvg.locator('circle').first()
  const px = await pCircle.getAttribute('cx')
  const py = await pCircle.getAttribute('cy')
  const box = await pSvg.boundingBox()
  if (box) {
    const sx = box.x + Number(px) / 640 * box.width
    const sy = box.y + Number(py) / 420 * box.height
    await page.mouse.move(sx, sy)
    await page.mouse.down()
    await page.mouse.move(sx + 60, sy + 30, { steps: 6 })
    await page.mouse.up()
    await page.waitForTimeout(200)
  }
  const px2 = await pCircle.getAttribute('cx')
  pass('viewNodeDraggable', px !== px2, `cx ${px} -> ${px2}`)

  await page.getByRole('button', { name: '保存修订' }).click()
  await page.waitForTimeout(900)
  const editedMark = await page.getByText('已人工修订', { exact: false }).count()
  pass('viewEditsSaved', editedMark > 0)

  await page.getByRole('button', { name: '恢复原始投影' }).click()
  await page.waitForTimeout(900)
  const restored = await page.getByText('已人工修订', { exact: false }).count()
  pass('viewEditsReset', restored === 0)

  pass('noJsErrors', errors.length === 0)
  if (errors.length) log('JS ERRORS:', errors.slice(0, 5).join(' | '))
} catch (e) {
  log('FATAL', e)
  checks.fatal = false
} finally {
  log('\n=== CHECKS ===')
  for (const [k, v] of Object.entries(checks)) log(`${v ? 'PASS' : 'FAIL'} ${k}`)
  if (Object.values(checks).some(v => !v)) process.exitCode = 1
  await browser.close()
}
