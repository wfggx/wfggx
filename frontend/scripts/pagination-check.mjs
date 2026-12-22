/**
 * 分页/搜索验收：文档、实例、术语三页真实浏览器交互。
 * 运行：node scripts/pagination-check.mjs [baseUrl]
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
// 定义处理逻辑：函数要素、控制台输出，封装可复用行为
function log(...a) { console.log(...a) }

// 定义处理逻辑：函数要素，封装可复用行为
async function info() {
  // 返回页码，交付给调用方或渲染层
  return page.evaluate(() => ({
    // 处理浏览器文档对象
    rows: document.querySelectorAll('tbody tr').length,
    // 处理DOM 查询、浏览器文档对象
    firstRow: (document.querySelector('tbody tr')?.innerText || '').replace(/\s+/g, ' ').slice(0, 80),
    // 处理DOM 查询、浏览器文档对象
    pager: (document.querySelector('.pager')?.innerText || '').replace(/\s+/g, ' '),
    // 处理浏览器文档对象
    jsPre: document.querySelectorAll('pre').length,
  }))
}

// 定义处理逻辑：函数要素、名称，封装可复用行为
async function checkPage(name, route, expectedLimit, searchPlaceholder, searchTerm) {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 before：保存当前计算或界面状态
  const before = await info()
  // 处理名称、JSON 编解码
  log(name, 'BEFORE', JSON.stringify(before))
  // 处理名称
  checks[`${name}_pageSize`] = before.rows > 0 && before.rows <= expectedLimit
  // 处理名称
  checks[`${name}_pager`] = before.pager.includes('共') && before.pager.includes('页')

  // 声明 next：名称、页码
  const next = page.getByRole('button', { name: '下一页' })
  // 条件分支：if (await next.isEnabled()) {，按判定结果选择执行路径
  if (await next.isEnabled()) {
    // 调用后端接口：await next.click()，获取或写入真实数据
    await next.click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(700)
    // 声明 after：保存当前计算或界面状态
    const after = await info()
    // 处理名称、JSON 编解码
    log(name, 'NEXT', JSON.stringify(after))
    // 处理名称
    checks[`${name}_nextPage`] = after.firstRow !== before.firstRow && after.rows <= expectedLimit
  // 处理} else {
  } else {
    // 处理名称、页码
    log(name, 'NEXT', 'disabled (single page)')
    // 处理名称
    checks[`${name}_nextPage`] = true
  }

  // 条件分支：if (searchPlaceholder) {，按判定结果选择执行路径
  if (searchPlaceholder) {
    // 声明 input：页码
    const input = page.getByPlaceholder(searchPlaceholder)
    // 调用后端接口：await input.fill(searchTerm)，获取或写入真实数据
    await input.fill(searchTerm)
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(900)
    // 声明 filtered：保存当前计算或界面状态
    const filtered = await info()
    // 处理名称、JSON 编解码
    log(name, 'SEARCH', JSON.stringify(filtered))
    // 处理名称
    checks[`${name}_search`] = filtered.rows > 0 && filtered.rows <= expectedLimit
  }
}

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

  // 调用后端接口：await checkPage('DOCUMENTS', '/documents', 10, '搜索标题/文号…', '，获取或写入真实数据
  await checkPage('DOCUMENTS', '/documents', 10, '搜索标题/文号…', 'ADRP')
  // 调用后端接口：await checkPage('INSTANCES', '/instances', 20, '搜索标签…', '战术'，获取或写入真实数据
  await checkPage('INSTANCES', '/instances', 20, '搜索标签…', '战术')
  // 调用后端接口：await checkPage('TERMS', '/terms', 20, 'canonical 或别名', '联合作，获取或写入真实数据
  await checkPage('TERMS', '/terms', 20, 'canonical 或别名', '联合作战')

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
