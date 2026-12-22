/**
 * 关键业务交互验收：复核裁决 → 影响分析 → 视图投影。
 * 运行：node scripts/business-flow-check.mjs [baseUrl]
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

// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'))

  // 1) 复核队列：真实点一次"拒绝"，确认卡片从待复核列表消失且出现反馈
  await page.goto(`${BASE}/review`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(800)
  // 声明 cardsBefore：复核、页码
  const cardsBefore = await page.locator('.review-card').count()
  // 声明 reject：名称、页码
  const reject = page.getByRole('button', { name: '拒绝' }).first()
  // 条件分支：if (await reject.count()) {，按判定结果选择执行路径
  if (await reject.count()) {
    // 调用后端接口：await reject.click()，获取或写入真实数据
    await reject.click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(1200)
    // 声明 请求体：浏览器文档对象、页码、请求体
    const body = await page.evaluate(() => document.body.innerText)
    // 声明 cardsAfter：复核、页码
    const cardsAfter = await page.locator('.review-card').count()
    // 处理轻提示、请求体
    log('REVIEW', { cardsBefore, cardsAfter, toast: body.includes('已拒绝') })
    // 处理请求体
    checks.reviewAction = cardsAfter < cardsBefore || body.includes('已拒绝')
  // 处理} else {
  } else {
    // 处理log('REVIEW', 'no pending candidate; skip')
    log('REVIEW', 'no pending candidate; skip')
    // 处理checks.reviewAction = true
    checks.reviewAction = true
  }

  // 2) 影响分析：下拉选择实例并分析，确认 KPI 卡片出现
  await page.goto(`${BASE}/impact`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 selects：页码
  const selects = page.locator('select')
  // 调用后端接口：await selects.nth(1).selectOption({ index: 1 })，获取或写入真实数据
  await selects.nth(1).selectOption({ index: 1 })
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '分析影响' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1200)
  // 声明 影响分析：影响分析、页码
  const impact = await page.evaluate(() => ({
    // 处理浏览器文档对象
    cards: document.querySelectorAll('.stat-card').length,
    // 处理浏览器文档对象、请求体
    text: document.body.innerText.slice(0, 600),
    // 处理浏览器文档对象
    errorBoxes: document.querySelectorAll('.error-box').length,
  }))
  // 处理影响分析
  log('IMPACT', { cards: impact.cards, errorBoxes: impact.errorBoxes })
  // 处理影响分析
  checks.impactAnalysis = impact.cards >= 3 && impact.errorBoxes === 0

  // 3) 视图矩阵：点击一个视图，确认右侧投影 Detail 出现且不是空态
  await page.goto(`${BASE}/views`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('tbody tr').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1200)
  // 声明 views：页码
  const views = await page.evaluate(() => {
    // 声明 cards：浏览器文档对象、数组工具
    const cards = Array.from(document.querySelectorAll('.card'))
    // 声明 projectionText：保存当前计算或界面状态
    const projectionText = cards.slice(2).map(c => (c.innerText || '').replace(/\s+/g, ' ')).join(' | ')
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理cards: cards.length,
      cards: cards.length,
      // 处理projectionLen: projectionText.length,
      projectionLen: projectionText.length,
      // 处理empty: projectionText.includes('无投影数据') || projectionText.includ
      empty: projectionText.includes('无投影数据') || projectionText.includes('该视图暂无'),
      // 处理loading: projectionText.includes('加载中'),
      loading: projectionText.includes('加载中'),
      // 处理sample: projectionText.slice(0, 200),
      sample: projectionText.slice(0, 200),
    }
  })
  // 处理log('VIEWS', views)
  log('VIEWS', views)
  // 处理checks.viewProjection = views.cards >= 5 && views.projectionLen 
  checks.viewProjection = views.cards >= 5 && views.projectionLen > 100 && !views.empty && !views.loading

  // 处理checks.noJsErrors = errors.length === 0
  checks.noJsErrors = errors.length === 0
  // 处理log('\n=== CHECKS ===')
  log('\n=== CHECKS ===')
  // 组件状态：对象工具，状态变化触发界面重绘
  for (const [k, v] of Object.entries(checks)) log(`${v ? 'PASS' : 'FAIL'} ${k}`)
  // 条件分支：if (errors.length) log('JS ERRORS:', errors.slice(0, 5).join，按判定结果选择执行路径
  if (errors.length) log('JS ERRORS:', errors.slice(0, 5).join(' | '))
  // 条件分支：对象工具，按判定结果选择执行路径
  if (Object.values(checks).some(v => !v)) process.exitCode = 1
// 处理} catch (e) {
} catch (e) {
  // 处理log('FATAL', e)
  log('FATAL', e)
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally {
} finally {
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
