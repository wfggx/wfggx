/**
 * 真实浏览器验收：登录 → 逐页截图 → 捕获 console 错误 / 页面异常 / 关键元素。
 * 运行：node scripts/e2e-visual-check.mjs [baseUrl]
 * 截图输出：frontend/.e2e-shots/ （.gitignore 排除）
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
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
// 处理fs.mkdirSync(OUT, { recursive: true })
fs.mkdirSync(OUT, { recursive: true })

// 声明 PAGES：保存当前计算或界面状态
const PAGES = [
  // 处理['dashboard', '/', '概览'],
  ['dashboard', '/', '概览'],
  // 处理['documents', '/documents', '文档管理'],
  ['documents', '/documents', '文档管理'],
  // 处理['terms', '/terms', '术语与本体'],
  ['terms', '/terms', '术语与本体'],
  // 处理任务要素
  ['task-ontology', '/task-ontology', '任务领域本体'],
  // 处理术语对齐
  ['alignment', '/alignment', '术语对齐'],
  // 处理要素抽取
  ['extraction', '/extraction', '要素抽取'],
  // 处理复核
  ['review', '/review', '复核队列'],
  // 处理['instances', '/instances', '知识实例'],
  ['instances', '/instances', '知识实例'],
  // 处理['views', '/views', '视图矩阵'],
  ['views', '/views', '视图矩阵'],
  // 处理图谱
  ['graph', '/graph', '全要素语义网'],
  // 处理影响分析
  ['impact', '/impact', '影响分析'],
  // 处理['subsets', '/subsets', '裁剪包'],
  ['subsets', '/subsets', '裁剪包'],
  // 处理上线验收
  ['acceptance', '/acceptance', '上线验收'],
  // 处理运行指标
  ['ops', '/ops', '运维中心'],
]

// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 launchOpts：保存当前计算或界面状态
const launchOpts = { headless: true }
// 条件分支：if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROM，按判定结果选择执行路径
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch(launchOpts)
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(`[console] ${m.text().slice(0, 200)}`) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(`[pageerror] ${String(e).slice(0, 200)}`))

// 定义处理逻辑：函数要素、控制台输出，封装可复用行为
function log(...a) { console.log(...a) }

// 异常保护：try {，避免界面崩溃
try {
  // 登录
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  // 处理页码
  log('LOGIN OK, url =', page.url())

  // 声明 report：保存当前计算或界面状态
  const report = []
  // 组件状态：名称，状态变化触发界面重绘
  for (const [key, route, name] of PAGES) {
    // 声明 before：保存当前计算或界面状态
    const before = errors.length
    // 声明 状态：状态
    let status = 'OK', note = ''
    // 异常保护：try {，避免界面崩溃
    try {
      // 调用后端接口：页码，获取或写入真实数据
      await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle', timeout: 30000 })
      // 调用后端接口：页码，获取或写入真实数据
      await page.waitForTimeout(800)
      // 统计渲染元素
      const info = await page.evaluate(() => ({
        // 处理浏览器文档对象
        tables: document.querySelectorAll('table').length,
        // 处理浏览器文档对象
        rows: document.querySelectorAll('tbody tr').length,
        // 处理浏览器文档对象
        cards: document.querySelectorAll('.card').length,
        // 处理浏览器文档对象
        errorBoxes: document.querySelectorAll('.error-box').length,
        // 处理浏览器文档对象
        spinners: document.querySelectorAll('.spinner').length,
        // 处理浏览器文档对象
        jsonPre: document.querySelectorAll('pre').length,
        // 处理浏览器文档对象
        buttons: document.querySelectorAll('button').length,
        // 处理浏览器文档对象、请求体
        bodyText: (document.body.innerText || '').slice(0, 30).replace(/\s+/g, ' '),
      }))
      // 处理note = `tables=${info.tables} rows=${info.rows} cards=${info.car
      note = `tables=${info.tables} rows=${info.rows} cards=${info.cards} errBox=${info.errorBoxes} spin=${info.spinners} pre=${info.jsonPre} btn=${info.buttons}`
      // 条件分支：状态，按判定结果选择执行路径
      if (info.errorBoxes > 0) status = 'WARN(error-box)'
      // 调用后端接口：页码，获取或写入真实数据
      await page.screenshot({ path: path.join(OUT, `${key}.png`), fullPage: true })
      // 处理状态、名称
      report.push({ key, name, status, note, pageErrors: errors.length - before })
    // 处理} catch (e) {
    } catch (e) {
      // 处理状态
      status = 'FAIL'
      // 处理字符串工具
      note = String(e).slice(0, 150)
      // 处理状态、名称
      report.push({ key, name, status, note, pageErrors: errors.length - before })
    }
  }

  // 处理log('\n=== 逐页渲染报告 ===')
  log('\n=== 逐页渲染报告 ===')
  // 遍历处理：for (const r of report) {，逐项生成或校验结果
  for (const r of report) {
    // 处理状态、名称
    log(`${r.status.padEnd(18)} ${r.name.padEnd(12)} | ${r.note} | jsErr=${r.pageErrors}`)
  }
  // 处理log(`\n截图目录: ${OUT}`)
  log(`\n截图目录: ${OUT}`)
  // 处理log(`总 JS 错误: ${errors.length}`)
  log(`总 JS 错误: ${errors.length}`)
  // 条件分支：if (errors.length) {，按判定结果选择执行路径
  if (errors.length) {
    // 处理log('--- 错误明细(前10) ---')
    log('--- 错误明细(前10) ---')
    // 遍历处理：errors.slice(0, 10).forEach(e => log('  ', e))，逐项生成或校验结果
    errors.slice(0, 10).forEach(e => log('  ', e))
  }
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
