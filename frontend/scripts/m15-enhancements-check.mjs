/**
 * M15 验收：术语对齐内容、力导向布局、视图节点编辑与流程动态流转。
 * 运行：node scripts/m15-enhancements-check.mjs [baseUrl]
 */
// 模块依赖：import { chromium } from 'playwright'，供本文件使用
import { chromium } from 'playwright'
// 模块依赖：节点，供本文件使用
import fs from 'node:fs'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 模块依赖：节点，供本文件使用
import { fileURLToPath } from 'node:url'

// 声明 SCRIPT_DIR：保存当前计算或界面状态
const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
// 声明 BASE：保存当前计算或界面状态
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 launchOpts：保存当前计算或界面状态
const launchOpts = { headless: true }
// 条件分支：if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROM，按判定结果选择执行路径
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch(launchOpts)
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))
// 声明 checks：保存当前计算或界面状态
const checks = {}
// 声明 log：控制台输出
const log = (...a) => console.log(...a)

// 定义处理逻辑：函数要素、名称，封装可复用行为
function pass(name, ok, detail = '') {
  // 处理名称
  checks[name] = Boolean(ok)
  // 处理名称
  log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' :: ' + detail : ''}`)
}

// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // ---------- 1. 术语对齐 ----------
  await page.goto(`${BASE}/alignment`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('select')
  // 声明 docSelect：页码
  const docSelect = page.locator('select').first()
  // 稳健选择：优先选有对齐数据的条令文档（ADRP/ATP），避免依赖固定索引
  const opts = await docSelect.locator('option').evaluateAll(
    // 遍历处理：els => els.map((e, i) => ({ i, value: e.value, text: e.textC，逐项生成或校验结果
    els => els.map((e, i) => ({ i, value: e.value, text: e.textContent || '' })))
  // 声明 target：保存当前计算或界面状态
  const target = opts.find(o => /ADRP|ATP|机动|斯特赖克/.test(o.text)) || opts.find(o => o.i > 0) || opts[0]
  // 条件分支：if (target) await docSelect.selectOption(target.value)，按判定结果选择执行路径
  if (target) await docSelect.selectOption(target.value)
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('table.data-table tbody tr', { timeout: 15000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 align：页码
  const align = await page.evaluate(() => {
    // 声明 row：DOM 查询、浏览器文档对象
    const row = document.querySelector('.data-table tbody tr')
    // 声明 cells：数组工具
    const cells = row ? Array.from(row.querySelectorAll('td')).map(td => td.innerText.trim()) : []
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理浏览器文档对象
      rows: document.querySelectorAll('.data-table tbody tr').length,
      // 处理surface: cells[1] || '', candidate: cells[2] || '',
      surface: cells[1] || '', candidate: cells[2] || '',
      // 处理DOM 查询、浏览器文档对象
      pager: (document.querySelector('.pager')?.innerText || '').replace(/\s+/g, ' '),
    }
  })
  // 处理JSON 编解码
  log('ALIGN', JSON.stringify(align))
  // 处理pass('alignmentSurfaceFilled', align.rows > 0 && align.surface !
  pass('alignmentSurfaceFilled', align.rows > 0 && align.surface !== '' && align.surface !== '—', align.surface)
  // 处理pass('alignmentCandidateFilled', align.candidate !== '' && align
  pass('alignmentCandidateFilled', align.candidate !== '' && align.candidate !== '—', align.candidate)
  // 处理pass('alignmentPagination', align.pager.includes('共') && align.p
  pass('alignmentPagination', align.pager.includes('共') && align.pager.includes('页'), align.pager.slice(0, 40))

  // ---------- 2. 力导向布局 ----------
  await page.goto(`${BASE}/graph`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.waitForSelector('.graph-wrap svg circle')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 circle：图谱、页码
  const circle = page.locator('.graph-wrap svg circle').first()
  // 声明 before：保存当前计算或界面状态
  const before = await circle.getAttribute('cx')
  // 声明 graphCard：页码
  const graphCard = page.locator('.card').filter({ hasText: '展示样式与链路裁剪' })
  // 调用后端接口：await graphCard.locator('select').nth(0).selectOption('force，获取或写入真实数据
  await graphCard.locator('select').nth(0).selectOption('force')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1000)
  // 声明 after：保存当前计算或界面状态
  const after = await circle.getAttribute('cx')
  // 处理pass('forceLayoutApplied', before !== after, `cx ${before} -> ${
  pass('forceLayoutApplied', before !== after, `cx ${before} -> ${after}`)
  // 声明 forceOption：保存当前计算或界面状态
  const forceOption = await graphCard.locator('select').nth(0).locator('option').allTextContents()
  // 处理pass('forceOptionVisible', forceOption.some(t => t.includes('力导向
  pass('forceOptionVisible', forceOption.some(t => t.includes('力导向')), forceOption.join('/'))

  // ---------- 3a. 流程类视图动态流转（OV-6c 现为标准序列图）----------
  await page.goto(`${BASE}/views`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('table.data-table tbody tr')
  // 调用后端接口：页码，获取或写入真实数据
  await page.getByText('OV-6c', { exact: true }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)

  // 声明 flowBtn：名称、页码
  const flowBtn = page.getByRole('button', { name: '播放流转' })
  // 处理pass('flowControlVisible', await flowBtn.isVisible())
  pass('flowControlVisible', await flowBtn.isVisible())
  // 声明 stepBadge：页码
  const stepBadge = page.locator('.badge').filter({ hasText: /步骤\s*\d+\/\d+/ })
  // 声明 stepBefore：保存当前计算或界面状态
  const stepBefore = await stepBadge.first().innerText()
  // 调用后端接口：await flowBtn.click()，获取或写入真实数据
  await flowBtn.click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1600)
  // 声明 stepAfter：保存当前计算或界面状态
  const stepAfter = await stepBadge.first().innerText()
  // 处理pass('flowAnimates', stepBefore !== stepAfter, `${stepBefore} ->
  pass('flowAnimates', stepBefore !== stepAfter, `${stepBefore} -> ${stepAfter}`)
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '暂停' }).click()

  // ---------- 3b. 视图节点编辑（用关联关系图 SV-1，具备可拖动 circle 节点）----------
  await page.getByText('SV-1', { exact: true }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.card svg circle')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '编辑节点关系' }).click()
  // 声明 pSvg：页码
  const pSvg = page.locator('.card svg').filter({ has: page.locator('circle') }).first()
  // 调用后端接口：await pSvg.scrollIntoViewIfNeeded()，获取或写入真实数据
  await pSvg.scrollIntoViewIfNeeded()
  // 声明 pCircle：保存当前计算或界面状态
  const pCircle = pSvg.locator('circle').first()
  // 声明 px：保存当前计算或界面状态
  const px = await pCircle.getAttribute('cx')
  // 声明 py：保存当前计算或界面状态
  const py = await pCircle.getAttribute('cy')
  // 声明 box：保存当前计算或界面状态
  const box = await pSvg.boundingBox()
  // 条件分支：if (box) {，按判定结果选择执行路径
  if (box) {
    // 声明 sx：数值工具
    const sx = box.x + Number(px) / 640 * box.width
    // 声明 sy：数值工具
    const sy = box.y + Number(py) / 420 * box.height
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.move(sx, sy)
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.down()
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.move(sx + 60, sy + 30, { steps: 6 })
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.up()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(200)
  }
  // 声明 px2：保存当前计算或界面状态
  const px2 = await pCircle.getAttribute('cx')
  // 处理pass('viewNodeDraggable', px !== px2, `cx ${px} -> ${px2}`)
  pass('viewNodeDraggable', px !== px2, `cx ${px} -> ${px2}`)

  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '保存修订' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 editedMark：页码
  const editedMark = await page.getByText('已人工修订', { exact: false }).count()
  // 处理pass('viewEditsSaved', editedMark > 0)
  pass('viewEditsSaved', editedMark > 0)

  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '恢复原始投影' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 restored：页码
  const restored = await page.getByText('已人工修订', { exact: false }).count()
  // 处理pass('viewEditsReset', restored === 0)
  pass('viewEditsReset', restored === 0)

  // 处理pass('noJsErrors', errors.length === 0)
  pass('noJsErrors', errors.length === 0)
  // 条件分支：if (errors.length) log('JS ERRORS:', errors.slice(0, 5).join，按判定结果选择执行路径
  if (errors.length) log('JS ERRORS:', errors.slice(0, 5).join(' | '))
// 处理} catch (e) {
} catch (e) {
  // 处理log('FATAL', e)
  log('FATAL', e)
  // 处理checks.fatal = false
  checks.fatal = false
// 处理} finally {
} finally {
  // 处理log('\n=== CHECKS ===')
  log('\n=== CHECKS ===')
  // 组件状态：对象工具，状态变化触发界面重绘
  for (const [k, v] of Object.entries(checks)) log(`${v ? 'PASS' : 'FAIL'} ${k}`)
  // 条件分支：对象工具，按判定结果选择执行路径
  if (Object.values(checks).some(v => !v)) process.exitCode = 1
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
