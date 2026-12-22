/**
 * M30 走查：①文档逐段对照 ②知识大脑按条令筛选 ③图谱聚焦/缩放/命中热区。
 * 运行：node scripts/m30-feature-check.mjs [baseUrl]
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
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))
// 定义处理逻辑：函数要素、控制台输出，封装可复用行为
function log(...a) { console.log(...a) }
// 声明 outDir：保存当前计算或界面状态
const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
// 处理fs.mkdirSync(outDir, { recursive: true })
fs.mkdirSync(outDir, { recursive: true })

// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 条件分支：页码，按判定结果选择执行路径
  if (await page.locator('.demo-account').count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.locator('.demo-account').click()
  // 处理} else {
  } else {
    // 调用后端接口：页码，获取或写入真实数据
    await page.locator('input').first().fill('admin')
    // 调用后端接口：页码，获取或写入真实数据
    await page.locator('input[type=password]').fill('Admin@12345')
  }
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'))

  // ===== ① 文档逐段对照 =====
  await page.goto(`${BASE}/documents`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 docListHasTranslationCol：页码
  const docListHasTranslationCol = (await page.locator('th').allTextContents()).some(t => t.includes('译文'))
  // 声明 hasTransBadge：页码
  const hasTransBadge = await page.locator('td .badge-ok', { hasText: '段' }).count()
  // 点开一个含译文的文档的第二列（译文列链接）
  const transLink = page.locator('td .badge-ok').filter({ hasText: '段' }).first()
  // 条件分支：if (await transLink.count()) {，按判定结果选择执行路径
  if (await transLink.count()) {
    // 调用后端接口：await transLink.click()，获取或写入真实数据
    await transLink.click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(700)
  }
  // 声明 cmpRows：页码
  const cmpRows = await page.locator('.cmp-row').count()
  // 声明 cmpHead：页码
  const cmpHead = await page.locator('.cmp-head').count()
  // 调用后端接口：浏览器文档对象、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm30-document-compare.png'), fullPage: true })
  // 处理JSON 编解码
  log('DCOMPARE', JSON.stringify({ docListHasTranslationCol, hasTransBadge, cmpRows, cmpHead }))

  // 切到「逐段对照」页签再确认
  const cmpTab = page.getByRole('button', { name: /逐段对照/ })
  // 条件分支：页码，按判定结果选择执行路径
  if (await cmpTab.count()) { await cmpTab.click(); await page.waitForTimeout(600) }
  // 声明 cmpRows2：页码
  const cmpRows2 = await page.locator('.cmp-row').count()
  // 声明 firstSrc：页码
  const firstSrc = await page.locator('.cmp-row .cmp-src .cmp-text').first().textContent().catch(() => '')
  // 声明 firstTgt：页码
  const firstTgt = await page.locator('.cmp-row .cmp-tgt textarea').first().inputValue().catch(() => '')
  // 调用后端接口：浏览器文档对象、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm30-document-compare-tab.png'), fullPage: true })
  // 处理JSON 编解码
  log('DCOMPARE_TAB', JSON.stringify({ cmpRows2, firstSrc: (firstSrc || '').slice(0, 30), firstTgt: (firstTgt || '').slice(0, 30) }))

  // ===== ②③ 知识大脑 =====
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.sit-svg', { timeout: 15000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1200)

  // 声明 docButtons：领域来源集合、领域来源、页码
  const docButtons = await page.locator('.sit-left .sit-domains .sit-domain').allTextContents()
  // 声明 hasDocFilter：保存当前计算或界面状态
  const hasDocFilter = docButtons.some(t => /ATP|ADRP|全部条令/.test(t))
  // 处理JSON 编解码
  log('DOC_FILTER', JSON.stringify({ count: docButtons.length, hasDocFilter, sample: docButtons.slice(-4) }))

  // 声明 initialNodes：页码、节点
  const initialNodes = await page.locator('.sit-node').count()
  // 声明 toolBtns：页码
  const toolBtns = await page.locator('.sit-tool').count()
  // 声明 hitCircles：页码
  const hitCircles = await page.locator('.sit-hit').count()
  // 处理JSON 编解码
  log('GRAPH_BASE', JSON.stringify({ initialNodes, toolBtns, hitCircles }))

  // 点一个节点 → 聚焦 1 跳
  await page.locator('.sit-node').first().click({ force: true })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 声明 hop1：名称、页码
  const hop1 = page.getByRole('button', { name: '1 跳' })
  // 条件分支：页码，按判定结果选择执行路径
  if (await hop1.count()) { await hop1.click(); await page.waitForTimeout(400) }
  // 声明 focusNodes：页码、节点
  const focusNodes = await page.locator('.sit-node').count()
  // 处理JSON 编解码
  log('FOCUS', JSON.stringify({ focusNodes, reduced: focusNodes < initialNodes }))

  // 复位聚焦
  const allBtn = page.getByTitle('显示全部节点')
  // 条件分支：页码，按判定结果选择执行路径
  if (await allBtn.count()) { await allBtn.click(); await page.waitForTimeout(300) }

  // 缩放：工具栏放大 + 滚轮
  const zoomLabel = await page.locator('.sit-tool-zoom').textContent()
  // 声明 zoomIn：页码
  const zoomIn = page.getByTitle('放大')
  // 条件分支：页码，按判定结果选择执行路径
  if (await zoomIn.count()) { await zoomIn.click(); await page.waitForTimeout(200) }
  // 声明 zoomLabel2：页码
  const zoomLabel2 = await page.locator('.sit-tool-zoom').textContent()
  // 声明 svg：页码
  const svg = page.locator('.sit-svg')
  // 声明 box：保存当前计算或界面状态
  const box = await svg.boundingBox()
  // 条件分支：if (box) {，按判定结果选择执行路径
  if (box) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.wheel(0, -240)
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(200)
  }
  // 声明 zoomLabel3：页码
  const zoomLabel3 = await page.locator('.sit-tool-zoom').textContent()
  // 处理JSON 编解码
  log('ZOOM', JSON.stringify({ before: zoomLabel, afterBtn: zoomLabel2, afterWheel: zoomLabel3 }))

  // 复位视图
  const resetBtn = page.getByTitle('复位视图')
  // 条件分支：页码，按判定结果选择执行路径
  if (await resetBtn.count()) { await resetBtn.click(); await page.waitForTimeout(200) }
  // 声明 transform：页码
  const transform = await page.locator('.sit-svg > g').first().getAttribute('transform')
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm30-brain.png'), fullPage: true })
  // 处理JSON 编解码
  log('RESET', JSON.stringify({ transform }))

  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
  // 处理JSON 编解码
  log('ERRORS', JSON.stringify(errors.slice(0, 20)))
  // 处理控制台输出
  console.log('DONE')
// 处理} catch (e) {
} catch (e) {
  // 处理控制台输出
  console.error('FAILED', e)
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
  // 处理process.exit(1)
  process.exit(1)
}
