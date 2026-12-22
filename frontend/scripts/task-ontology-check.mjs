/**
 * 任务领域本体页真实交互验收：搜索任务 → 查看详情 → 七要素覆盖核对。
 * 运行：node scripts/task-ontology-check.mjs [baseUrl]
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
  // 调用后端接口：页码、任务要素，获取或写入真实数据
  await page.goto(`${BASE}/task-ontology`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')

  // 声明 initial：页码
  const initial = await page.evaluate(() => ({
    // 处理浏览器文档对象
    rows: document.querySelectorAll('.data-table tbody tr').length,
    // 处理浏览器文档对象
    cards: document.querySelectorAll('.card').length,
    // 处理浏览器文档对象、请求体
    text: (document.body.innerText || '').slice(0, 160).replace(/\s+/g, ' '),
  }))
  // 处理JSON 编解码
  log('INITIAL', JSON.stringify(initial))

  // 搜索 ART 1.1.1
  const search = page.locator('input[placeholder="任务码或中英文名称"]')
  // 调用后端接口：await search.fill('1.1.1')，获取或写入真实数据
  await search.fill('1.1.1')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 searched：页码
  const searched = await page.evaluate(() => ({
    // 处理浏览器文档对象
    rows: document.querySelectorAll('.data-table tbody tr').length,
    // 处理DOM 查询、浏览器文档对象
    first: (document.querySelector('.data-table tbody tr')?.innerText || '').replace(/\s+/g, ' ').slice(0, 90),
  }))
  // 处理JSON 编解码
  log('SEARCH', JSON.stringify(searched))

  // 点击首行查看详情
  await page.locator('.data-table tbody tr').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 detail：页码
  const detail = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = document.body.innerText || ''
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理hasDetail: t.includes('任务详情 · ART'),
      hasDetail: t.includes('任务详情 · ART'),
      // 处理hasElements: t.includes('期望七要素'),
      hasElements: t.includes('期望七要素'),
      // 处理浏览器文档对象
      elementRows: document.querySelectorAll('.data-table tbody tr').length,
    }
  })
  // 处理JSON 编解码
  log('DETAIL', JSON.stringify(detail))

  // 核对覆盖：默认勾选任务期望要素，应覆盖完整
  await page.getByRole('button', { name: '核对覆盖' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 checked：页码
  const checked = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = document.body.innerText || ''
    // 声明 all：保存当前计算或界面状态
    const all = t.match(/覆盖率\s*(\d+)%/g) || []
    // 声明 last：保存当前计算或界面状态
    const last = all[all.length - 1]
    // 声明 m：保存当前计算或界面状态
    const m = last ? last.match(/(\d+)%/) : null
    // 返回数值工具，交付给调用方或渲染层
    return { covered: t.includes('覆盖完整'), coverage: m ? Number(m[1]) : null, missing: t.includes('缺失要素：无') }
  })
  // 处理JSON 编解码
  log('CHECK', JSON.stringify(checked))

  // 声明 outDir：保存当前计算或界面状态
  const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
  // 处理fs.mkdirSync(outDir, { recursive: true })
  fs.mkdirSync(outDir, { recursive: true })
  // 调用后端接口：页码、任务要素，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'task-ontology.png'), fullPage: true })

  // 声明 checks：保存当前计算或界面状态
  const checks = {
    // 处理taskListRendered: initial.rows >= 10 && initial.cards >= 6,
    taskListRendered: initial.rows >= 10 && initial.cards >= 6,
    // 处理searchWorks: searched.rows > 0 && searched.first.includes('1.1.1
    searchWorks: searched.rows > 0 && searched.first.includes('1.1.1'),
    // 处理detailLoaded: detail.hasDetail && detail.hasElements,
    detailLoaded: detail.hasDetail && detail.hasElements,
    // 处理checkCoverage: checked.coverage === 100 && checked.covered && ch
    checkCoverage: checked.coverage === 100 && checked.covered && checked.missing,
    // 处理noJsErrors: errors.length === 0,
    noJsErrors: errors.length === 0,
  }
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
