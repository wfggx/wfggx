/** M34 真实数据走查：基础本体图谱、领域本体多维图谱、术语关系、基于领域本体的要素加工。 */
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
// 声明 report：保存当前计算或界面状态
const report = {}

// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 条件分支：页码，按判定结果选择执行路径
  if (await page.locator('.demo-account').count()) await page.locator('.demo-account').click()
  // 条件分支：else {，按判定结果选择执行路径
  else {
    // 调用后端接口：页码，获取或写入真实数据
    await page.locator('input').first().fill('admin')
    // 调用后端接口：页码，获取或写入真实数据
    await page.locator('input[type=password]').fill('Admin@12345')
  }
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'))

  // 1. 菜单顺序（要素加工必须位于领域本体之后）
  const nav = await page.locator('.nav-item').allInnerTexts()
  // 处理report.navOrder = nav
  report.navOrder = nav
  // 处理report.orderOk = nav.indexOf('领域本体') < nav.indexOf('要素加工')
  report.orderOk = nav.indexOf('领域本体') < nav.indexOf('要素加工')
    // 处理&& nav.indexOf('本体管理') < nav.indexOf('要素加工')
    && nav.indexOf('本体管理') < nav.indexOf('要素加工')

  // 2. 本体管理 → 基础本体图谱
  await page.goto(`${BASE}/terms`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理report.foundation = {
  report.foundation = {
    // 处理页码
    circles: await page.locator('.ontograph-svg circle').count(),
    // 处理页码
    kpis: await page.locator('.stat-card').allInnerTexts(),
    // 处理页码
    relRows: await page.locator('.data-table tbody tr').count(),
    // 处理页码
    desc: await page.locator('.page-desc').count(),
  }
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm34-foundation-graph.png'), fullPage: true })

  // 3. 标准术语集 ↔ 术语库关系说明
  await page.getByRole('button', { name: /标准术语集/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理report.termRelation = {
  report.termRelation = {
    // 处理页码、请求体
    hasMainData: (await page.locator('body').innerText()).includes('主数据与运行投影'),
    // 处理页码
    rows: await page.locator('.data-table tbody tr').count(),
  }
  // 调用后端接口：标准、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm34-standard-terms.png'), fullPage: true })

  // 4. 领域本体 → 领域本体图谱 + 多维筛选
  await page.goto(`${BASE}/task-ontology`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.ontograph-svg', { timeout: 15000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 处理report.domainGraph = {
  report.domainGraph = {
    // 处理页码
    circles: await page.locator('.ontograph-svg circle').count(),
    // 处理页码
    kpis: await page.locator('.stat-card').allInnerTexts(),
  }
  // 调用后端接口：领域来源、图谱、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm34-domain-graph.png'), fullPage: true })
  // 选择「本体要素类型 = 规则」+「领域来源 = 内部标准术语集」
  const selects = page.locator('.card select.select')
  // 调用后端接口：规则通道，获取或写入真实数据
  await selects.nth(0).selectOption('rule')
  // 调用后端接口：await selects.nth(2).selectOption('internal_standard')，获取或写入真实数据
  await selects.nth(2).selectOption('internal_standard')
  // 定义处理逻辑：页码，封装可复用行为
  await page.waitForFunction(() => {
    // 声明 k：浏览器文档对象
    const k = [...document.querySelectorAll('.stat-card')].map(e => e.innerText).join(' ')
    // 返回return k.includes('当前命中\n30\n') || k.includes('当前命中\n138\n')，交付给调用方或渲染层
    return k.includes('当前命中\n30\n') || k.includes('当前命中\n138\n')
  // 处理}, null, { timeout: 15000 })
  }, null, { timeout: 15000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.ontograph-svg', { timeout: 15000 })
  // 处理report.domainFiltered = {
  report.domainFiltered = {
    // 处理页码
    circles: await page.locator('.ontograph-svg circle').count(),
    // 处理页码
    kpis: await page.locator('.stat-card').allInnerTexts(),
    // 处理页码
    rows: await page.locator('.data-table tbody tr').count(),
  }
  // 调用后端接口：领域来源、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm34-domain-filtered.png'), fullPage: true })

  // 5. 要素加工 → 基于领域本体抽取
  await page.goto(`${BASE}/extraction`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 exText：页码、请求体
  const exText = await page.locator('body').innerText()
  // 处理要素抽取
  report.extraction = {
    // 处理hasBasis: exText.includes('抽取依据 · 领域本体范围'),
    hasBasis: exText.includes('抽取依据 · 领域本体范围'),
    // 处理hasToInstances: exText.includes('全部合规候选进知识实例'),
    hasToInstances: exText.includes('全部合规候选进知识实例'),
    // 处理hasGeneralBasedOnOntology: exText.includes('通用要素抽取（基于领域本体）'),
    hasGeneralBasedOnOntology: exText.includes('通用要素抽取（基于领域本体）'),
  }
  // 调用后端接口：要素抽取、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'm34-extraction.png'), fullPage: true })

  // 6. 全路由错误检查
  const routes = ['/', '/acceptance', '/documents', '/terms', '/task-ontology',
                  // 处理要素抽取、术语对齐、影响分析、运行指标
                  '/alignment', '/extraction', '/instances', '/impact', '/ops']
  // 处理report.routes = {}
  report.routes = {}
  // 遍历处理：for (const r of routes) {，逐项生成或校验结果
  for (const r of routes) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.goto(`${BASE}${r}`, { waitUntil: 'networkidle' })
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(200)
    // 处理report.routes[r] = {
    report.routes[r] = {
      // 处理页码
      desc: await page.locator('.page-desc, .sit-stage-desc').count(),
      // 处理页码、请求体
      textLen: (await page.locator('body').innerText()).length,
    }
  }
  // 处理report.errors = errors
  report.errors = errors
  // 处理控制台输出、JSON 编解码
  console.log(JSON.stringify(report, null, 2))
// 处理} finally {
} finally {
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
