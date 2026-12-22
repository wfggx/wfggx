/**
 * M14 真实浏览器验收：中文主名称、候选确认入口、实例修订、视图三维筛选、图谱样式/跳数。
 * 运行：node scripts/m14-governance-check.mjs [baseUrl]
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
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // 1) 术语页：中文主名称 + 候选页签 + 本体冻结
  await page.goto(`${BASE}/terms`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')
  // 声明 terms：页码
  const terms = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = document.body.innerText || ''
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理header: t.includes('中文主名称') && t.includes('英文名（详情）'),
      header: t.includes('中文主名称') && t.includes('英文名（详情）'),
      // 处理candidateTab: t.includes('待确认候选'),
      candidateTab: t.includes('待确认候选'),
      // 处理DOM 查询、浏览器文档对象
      firstTerm: (document.querySelector('.data-table tbody tr')?.innerText || '').replace(/\s+/g, ' ').slice(0, 60),
    }
  })
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '领域本体节点' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 ontology：页码
  const ontology = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = document.body.innerText || ''
    // 返回冻结不可编辑，交付给调用方或渲染层
    return { frozen: t.includes('已冻结'), header: t.includes('英文名') }
  })
  // 处理JSON 编解码
  log('TERMS', JSON.stringify(terms), 'ONTOLOGY', JSON.stringify(ontology))

  // 2) 实例页：人工修订入口
  await page.goto(`${BASE}/instances`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '修订' }).first().click()
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '人工修订归属' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 instanceEdit：页码
  const instanceEdit = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = document.body.innerText || ''
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理form: t.includes('人工修订') && t.includes('中文主名称') && t.includes('英
      form: t.includes('人工修订') && t.includes('中文主名称') && t.includes('英文名（详情）'),
      // 处理dimensions: t.includes('领域（逗号分隔）') && t.includes('视图代号（逗号分隔）'),
      dimensions: t.includes('领域（逗号分隔）') && t.includes('视图代号（逗号分隔）'),
    }
  })
  // 处理JSON 编解码
  log('INSTANCE_EDIT', JSON.stringify(instanceEdit))

  // 3) 视图页：领域/类型/链路筛选
  await page.goto(`${BASE}/views`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')
  // 声明 viewFilters：页码
  const viewFilters = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = document.body.innerText || ''
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理facets: t.includes('按领域 / 类型 / 链路选择展示数据'),
      facets: t.includes('按领域 / 类型 / 链路选择展示数据'),
      // 处理浏览器文档对象
      selects: document.querySelectorAll('.form-row select').length >= 3,
    }
  })
  // 处理JSON 编解码
  log('VIEW_FILTERS', JSON.stringify(viewFilters))

  // 4) 图谱：样式/跳数/链路 + 子图裁剪
  await page.goto(`${BASE}/graph`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.waitForSelector('.graph-wrap svg circle')
  // 声明 before：页码
  const before = await page.evaluate(() => ({
    // 处理浏览器文档对象、请求体
    styleUI: (document.body.innerText || '').includes('展示样式与链路裁剪'),
    // 处理浏览器文档对象、图谱
    nodes: document.querySelectorAll('.graph-wrap svg circle').length,
  }))
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.locator('.graph-wrap svg circle').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 声明 graphCard：页码
  const graphCard = page.locator('.card').filter({ hasText: '展示样式与链路裁剪' })
  // 调用后端接口：await graphCard.locator('select').nth(0).selectOption('ring'，获取或写入真实数据
  await graphCard.locator('select').nth(0).selectOption('ring')
  // 调用后端接口：await graphCard.locator('select').nth(1).selectOption('1')，获取或写入真实数据
  await graphCard.locator('select').nth(1).selectOption('1')
  // 调用后端接口：页码，获取或写入真实数据
  await page.getByText('任务层级', { exact: true }).click()
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '按当前节点裁剪' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1000)
  // 声明 after：页码
  const after = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = document.body.innerText || ''
    // 声明 m：保存当前计算或界面状态
    const m = t.match(/语义网（(\d+) 节点/)
    // 返回数值工具，交付给调用方或渲染层
    return { nodes: m ? Number(m[1]) : null, subgraphNotice: t.includes('已按 1 跳裁剪') }
  })
  // 处理JSON 编解码
  log('GRAPH', JSON.stringify(before), JSON.stringify(after))


  // 声明 checks：保存当前计算或界面状态
  const checks = {
    // 处理termsChineseColumns: terms.header,
    termsChineseColumns: terms.header,
    // 处理candidateWorkflowUI: terms.candidateTab,
    candidateWorkflowUI: terms.candidateTab,
    // 处理冻结不可编辑
    ontologyFrozen: ontology.frozen && ontology.header,
    // 处理instanceEditUI: instanceEdit.form && instanceEdit.dimensions,
    instanceEditUI: instanceEdit.form && instanceEdit.dimensions,
    // 处理viewFacetUI: viewFilters.facets && viewFilters.selects,
    viewFacetUI: viewFilters.facets && viewFilters.selects,
    // 处理graphStyleUI: before.styleUI,
    graphStyleUI: before.styleUI,
    // 处理graphSubgraphApplied: after.subgraphNotice && after.nodes != nul
    graphSubgraphApplied: after.subgraphNotice && after.nodes != null,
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
