/**
 * M32 走查：标准术语集（六类要素 + DM2 绑定）与功能名称去小字。
 * 运行：node scripts/m32-standard-term-check.mjs [baseUrl]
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

  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/terms`, { waitUntil: 'networkidle' })
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /标准术语集/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 kpiLabels：中文字段标签映射、页码
  const kpiLabels = await page.locator('.stat-card .stat-label, .stat-card .text-sm').allTextContents()
  // 声明 rows：页码
  const rows = await page.locator('.data-table tbody tr').count()
  // 声明 firstRow：页码
  const firstRow = rows ? await page.locator('.data-table tbody tr').first().innerText() : ''
  // 声明 typeFilter：页码
  const typeFilter = await page.locator('select').count()
  // 调用后端接口：标准、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm32-standard-terms.png'), fullPage: true })

  // 声明 descCounts：保存当前计算或界面状态
  const descCounts = {}
  // 遍历处理：图谱、任务要素，逐项生成或校验结果
  for (const route of ['/terms', '/documents', '/task-ontology', '/', '/views', '/graph']) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle' })
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(250)
    // 处理页码
    descCounts[route] = await page.locator('.page-desc').count()
  }

  // 处理控制台输出、JSON 编解码
  console.log('M32', JSON.stringify({
    // 处理kpiLabels: kpiLabels.slice(0, 9), rows, firstRow: firstRow.slice
    kpiLabels: kpiLabels.slice(0, 9), rows, firstRow: firstRow.slice(0, 140),
    // 处理typeFilter, descCounts, errors: errors.slice(0, 5),
    typeFilter, descCounts, errors: errors.slice(0, 5),
  }))
// 处理} catch (e) {
} catch (e) {
  // 处理控制台输出
  console.error('M32 FAILED', e)
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally {
} finally {
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
