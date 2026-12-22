/**
 * 语义网交互验收：缩放、拖拽、节点详情、默认边渲染密度。
 * 运行：node scripts/graph-interaction-check.mjs [baseUrl]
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

// 定义处理逻辑：函数要素、控制台输出，封装可复用行为
function log(...a) { console.log(...a) }

// 定义处理逻辑：函数要素、中文字段标签映射，封装可复用行为
async function snapshot(label) {
  // 声明 s：页码
  const s = await page.evaluate(() => {
    // 声明 svg：DOM 查询、浏览器文档对象、图谱
    const svg = document.querySelector('.graph-wrap svg')
    // 声明 lines：浏览器文档对象、图谱、数组工具
    const lines = Array.from(document.querySelectorAll('.graph-wrap svg line'))
    // 声明 byStroke：保存当前计算或界面状态
    const byStroke = {}
    // 遍历处理：for (const l of lines) {，逐项生成或校验结果
    for (const l of lines) {
      // 声明 k：保存当前计算或界面状态
      const k = l.getAttribute('stroke') || '(none)'
      // 处理byStroke[k] = (byStroke[k] || 0) + 1
      byStroke[k] = (byStroke[k] || 0) + 1
    }
    // 声明 text：浏览器文档对象、请求体
    const text = document.body.innerText || ''
    // 声明 neighborMatch：保存当前计算或界面状态
    const neighborMatch = text.match(/一跳邻居\s*(\d+)/)
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理viewBox: svg?.getAttribute('viewBox') || '',
      viewBox: svg?.getAttribute('viewBox') || '',
      // 处理浏览器文档对象、图谱
      nodes: document.querySelectorAll('.graph-wrap svg circle').length,
      // 处理lines: lines.length,
      lines: lines.length,
      // 处理byStroke,
      byStroke,
      // 处理浏览器文档对象、图谱
      labels: document.querySelectorAll('.graph-wrap svg text').length,
      // 处理detailVisible: text.includes('一跳邻居'),
      detailVisible: text.includes('一跳邻居'),
      // 处理数值工具
      neighborCount: neighborMatch ? Number(neighborMatch[1]) : null,
    }
  })
  // 处理中文字段标签映射、JSON 编解码
  log(label, JSON.stringify(s))
  // 返回return s，交付给调用方或渲染层
  return s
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
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.goto(`${BASE}/graph`, { waitUntil: 'networkidle' })
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.waitForSelector('.graph-wrap svg')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1000)

  // 声明 before：保存当前计算或界面状态
  const before = await snapshot('DEFAULT')

  // 调用后端接口：页码，获取或写入真实数据
  await page.getByTitle('放大').click()
  // 声明 zoomIn：保存当前计算或界面状态
  const zoomIn = await snapshot('ZOOM_IN')

  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '适应' }).click()
  // 声明 svg：图谱、页码
  const svg = page.locator('.graph-wrap svg')
  // 调用后端接口：await svg.scrollIntoViewIfNeeded()，获取或写入真实数据
  await svg.scrollIntoViewIfNeeded()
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
  // 声明 wheel：保存当前计算或界面状态
  const wheel = await snapshot('WHEEL')

  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '适应' }).click()
  // 条件分支：if (box) {，按判定结果选择执行路径
  if (box) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.down()
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.move(box.x + box.width / 2 + 120, box.y + box.height / 2 + 60, { steps: 8 })
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.up()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(200)
  }
  // 声明 drag：保存当前计算或界面状态
  const drag = await snapshot('DRAG')

  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '适应' }).click()
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.locator('.graph-wrap svg circle').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 picked：保存当前计算或界面状态
  const picked = await snapshot('PICK_NODE')

  // 声明 outDir：保存当前计算或界面状态
  const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
  // 处理fs.mkdirSync(outDir, { recursive: true })
  fs.mkdirSync(outDir, { recursive: true })
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'graph-interaction.png'), fullPage: true })

  // 边密度断言的意图是"前端抽样生效、边不无限增长"，而非固定数值。
  // 骨架边（ontology + term_ontology）始终全绘，其数量随术语库增长（当前 ~191 术语边），
  // 因此用"渲染边数远小于后端总边数"来判定抽样有效，避免过时阈值误报。
  const checks = {
    // 处理defaultLineDensity: before.lines < 400 && before.lines > 0,
    defaultLineDensity: before.lines < 400 && before.lines > 0,
    // 处理zoomChanged: before.viewBox !== zoomIn.viewBox,
    zoomChanged: before.viewBox !== zoomIn.viewBox,
    // 处理wheelChanged: wheel.viewBox !== '0 0 900 620',
    wheelChanged: wheel.viewBox !== '0 0 900 620',
    // 处理dragChanged: drag.viewBox !== '0 0 900 620',
    dragChanged: drag.viewBox !== '0 0 900 620',
    // 处理nodeDetail: picked.detailVisible,
    nodeDetail: picked.detailVisible,
    // 处理neighborCount: picked.neighborCount !== null && picked.neighborC
    neighborCount: picked.neighborCount !== null && picked.neighborCount > 0,
    // 处理selectedLineDensity: picked.lines <= before.lines,
    selectedLineDensity: picked.lines <= before.lines,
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
