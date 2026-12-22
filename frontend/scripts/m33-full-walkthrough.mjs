/** M33 全功能真实数据走查：遍历全部 10 个页面，检查渲染与 JS 错误。 */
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

// 声明 routes：上线验收、任务要素
const routes = ['/', '/acceptance', '/documents', '/terms', '/task-ontology',
                // 处理要素抽取、术语对齐、影响分析、运行指标
                '/alignment', '/extraction', '/instances', '/impact', '/ops']
// 声明 结果：结果
const result = {}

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

  // 遍历处理：for (const r of routes) {，逐项生成或校验结果
  for (const r of routes) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.goto(`${BASE}${r}`, { waitUntil: 'networkidle' })
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(350)
    // 处理结果
    result[r] = {
      // 处理标题、页码
      title: (await page.locator('h1').first().innerText().catch(() => '')).slice(0, 40),
      // 处理页码
      rows: await page.locator('.data-table tbody tr').count(),
      // 处理页码
      cards: await page.locator('.stat-card, .kpi-card').count(),
      // 处理页码
      desc: await page.locator('.page-desc, .sit-stage-desc').count(),
      // 处理页码、请求体
      textLen: (await page.locator('body').innerText()).length,
    }
  }

  // 标准术语集页签专项核验
  await page.goto(`${BASE}/terms`, { waitUntil: 'networkidle' })
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /标准术语集/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 stdRows：页码
  const stdRows = await page.locator('.data-table tbody tr').count()
  // 声明 stdKpi：页码
  const stdKpi = await page.locator('.stat-card, .kpi-card').allInnerTexts()
  // 调用后端接口：标准、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm33-standard-terms.png'), fullPage: true })

  // 知识大脑专项核验
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(800)
  // 声明 brainNodes：页码、节点
  const brainNodes = await page.locator('.sit-node, [data-node-id]').count()
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm33-knowledge-brain.png'), fullPage: true })

  // 处理控制台输出、JSON 编解码
  console.log('M33', JSON.stringify({
    // 处理结果
    routes: result, stdRows, stdKpi: stdKpi.slice(0, 8), brainNodes,
    // 处理errors: errors.slice(0, 8), errorCount: errors.length,
    errors: errors.slice(0, 8), errorCount: errors.length,
  // 处理}, null, 2))
  }, null, 2))
// 处理} catch (e) {
} catch (e) {
  // 处理控制台输出
  console.error('M33 FAILED', e)
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally {
} finally {
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
