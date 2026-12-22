/**
 * ATP 3-21.21 条令真实演练：展示第二本条令导入解析后的真实数据在界面上的效果。
 * 运行：node scripts/atp-walkthrough.mjs
 * 截图：frontend/.e2e-shots/atp-run/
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
// 声明 OUT：ATP 条令
const OUT = path.resolve(SCRIPT_DIR, '..', '.e2e-shots', 'atp-run')
// 处理fs.mkdirSync(OUT, { recursive: true })
fs.mkdirSync(OUT, { recursive: true })
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 launchOpts：保存当前计算或界面状态
const launchOpts = { headless: true }
// 条件分支：if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROM，按判定结果选择执行路径
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch(launchOpts)
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1440, height: 960 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text().slice(0, 160)) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e).slice(0, 160)))
// 声明 log：控制台输出
const log = (...a) => console.log(...a)
// 声明 report：保存当前计算或界面状态
const report = { steps: [], errors }
// 声明 n：保存当前计算或界面状态
let n = 0
// 定义处理逻辑：函数要素、名称，封装可复用行为
async function shot(name, note) {
  // 处理n += 1
  n += 1
  // 声明 file：字符串工具、名称
  const file = `${String(n).padStart(2, '0')}-${name}.png`
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, file), fullPage: true })
  // 声明 text：浏览器文档对象、页码、请求体
  const text = (await page.evaluate(() => document.body.innerText || '')).replace(/\s+/g, ' ')
  // 处理名称、页码
  report.steps.push({ step: n, name, file, note, url: page.url(), head: text.slice(0, 420) })
  // 处理名称
  log(`  [shot ${n}] ${name} — ${note}`)
}
// 定义处理逻辑：函数要素，封装可复用行为
async function goto(route) {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle', timeout: 30000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
}
// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：await goto('/login')，获取或写入真实数据
  await goto('/login')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  // 处理log('LOGIN OK\n')
  log('LOGIN OK\n')

  // 概览
  log('=== 概览 ===')
  // 调用后端接口：await goto('/')，获取或写入真实数据
  await goto('/')
  // 调用后端接口：await shot('dashboard', '工作台：文档3/实例456')，获取或写入真实数据
  await shot('dashboard', '工作台：文档3/实例456')

  // 文档管理：ATP 文档
  log('=== 文档管理 ===')
  // 调用后端接口：await goto('/documents')，获取或写入真实数据
  await goto('/documents')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.data-table tbody tr', { hasText: 'ATP 3-21.21' }).locator('a').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(800)
  // 声明 atpPara：浏览器文档对象、页码
  const atpPara = await page.evaluate(() => [...document.querySelectorAll('.card .spread.text-sm')].slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 100)))
  // 处理report.atpParagraphs = atpPara
  report.atpParagraphs = atpPara
  // 调用后端接口：ATP 条令，获取或写入真实数据
  await shot('documents-atp', `ATP 3-21.21 段落：${atpPara[0] || ''}`)

  // 术语对齐：选 ATP
  log('=== 术语对齐 ===')
  // 调用后端接口：术语对齐，获取或写入真实数据
  await goto('/alignment')
  // 定义处理逻辑：页码，封装可复用行为
  await page.locator('select').first().evaluate((el) => {
    // 声明 opt：保存当前计算或界面状态
    const opt = [...el.options].find(o => (o.textContent || '').includes('ATP 3-21.21'))
    // 条件分支：if (opt) { el.value = opt.value; el.dispatchEvent(new Event(，按判定结果选择执行路径
    if (opt) { el.value = opt.value; el.dispatchEvent(new Event('change', { bubbles: true })) }
  })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 alignInfo：页码
  const alignInfo = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 声明 m：保存当前计算或界面状态
    const m = t.match(/共\s*(\d+)\s*条候选/)
    // 声明 rows：浏览器文档对象
    const rows = [...document.querySelectorAll('.data-table tbody tr')].slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 110))
    // 返回总条数，交付给调用方或渲染层
    return { total: m ? m[1] : '?', rows }
  })
  // 处理术语对齐
  report.alignment = alignInfo
  // 调用后端接口：术语对齐、总条数、ATP 条令，获取或写入真实数据
  await shot('alignment-atp', `ATP 对齐候选 ${alignInfo.total} 条：${alignInfo.rows[0] || ''}`)

  // 实例：ATP 新实例
  log('=== 知识实例 ===')
  // 调用后端接口：await goto('/instances')，获取或写入真实数据
  await goto('/instances')
  // 声明 instInfo：页码
  const instInfo = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 声明 m：保存当前计算或界面状态
    const m = t.match(/实例（(\d+)）/)
    // 返回总条数，交付给调用方或渲染层
    return { total: m ? m[1] : '?', head: t.slice(t.indexOf('实例（'), t.indexOf('实例（') + 160) }
  })
  // 处理report.instances = instInfo
  report.instances = instInfo
  // 调用后端接口：总条数、ATP 条令，获取或写入真实数据
  await shot('instances-atp', `实例总数 ${instInfo.total}`)

  // 图谱：含 ATP 新实例
  log('=== 图谱 ===')
  // 调用后端接口：图谱，获取或写入真实数据
  await goto('/graph')
  // 声明 graphInfo：页码
  const graphInfo = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 声明 m：保存当前计算或界面状态
    const m = t.match(/基础本体\s*(\d+)\s*领域任务\s*(\d+)\s*实例\s*(\d+)\s*术语\s*(\d+)\s*关系边\s*(\d+)/)
    // 返回return m ? { ontology: m[1], tasks: m[2], instances: m[3], t，交付给调用方或渲染层
    return m ? { ontology: m[1], tasks: m[2], instances: m[3], terms: m[4], edges: m[5] } : t.slice(0, 200)
  })
  // 处理图谱
  report.graph = graphInfo
  // 调用后端接口：图谱、JSON 编解码、ATP 条令，获取或写入真实数据
  await shot('graph-atp', `图谱规模：实例 ${JSON.stringify(graphInfo)}`)

  // 视图矩阵
  log('=== 视图 ===')
  // 调用后端接口：await goto('/views')，获取或写入真实数据
  await goto('/views')
  // 调用后端接口：ATP 条令，获取或写入真实数据
  await shot('views-atp', '52 视图矩阵（含 ATP 实例投影）')

  // 上线验收
  log('=== 验收 ===')
  // 调用后端接口：上线验收，获取或写入真实数据
  await goto('/acceptance')
  // 声明 accInfo：页码
  const accInfo = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 声明 m：保存当前计算或界面状态
    const m = t.match(/通过\s*(\d+)\s*\/\s*(\d+)\s*项门禁/)
    // 声明 full：保存当前计算或界面状态
    const full = t.match(/四维归属完整率[^\n]{0,60}/)
    // 返回return { gate: m ? `${m[1]}/${m[2]}` : '?', dim: full ? full，交付给调用方或渲染层
    return { gate: m ? `${m[1]}/${m[2]}` : '?', dim: full ? full[0].slice(0, 70) : '' }
  })
  // 处理上线验收
  report.acceptance = accInfo
  // 调用后端接口：上线验收、ATP 条令，获取或写入真实数据
  await shot('acceptance-atp', `门禁 ${accInfo.gate}：${accInfo.dim}`)

  // 处理report.ok = true
  report.ok = true
  // 处理log('\n=== ATP 演练完成 ===', `共 ${report.steps.length} 步，JS 错误 ${er
  log('\n=== ATP 演练完成 ===', `共 ${report.steps.length} 步，JS 错误 ${errors.length}`)
// 处理} catch (e) {
} catch (e) {
  // 处理字符串工具
  report.ok = false; report.fatal = String(e); log('FATAL', e); process.exitCode = 1
// 处理} finally {
} finally {
  // 处理JSON 编解码
  fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(report, null, 2))
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
