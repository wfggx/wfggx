/**
 * 精准度底座验收：验证四环节修复在真实界面生效 + 无 JS 错误。
 * 运行：node scripts/precision-check.mjs [baseUrl]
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

// 声明 checks：保存当前计算或界面状态
const checks = {}
// 异常保护：try {，避免界面崩溃
try {
  // 登录
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 声明 userInput：页码
  const userInput = await page.locator('input').first()
  // 调用后端接口：await userInput.fill('admin')，获取或写入真实数据
  await userInput.fill('admin')
  // 声明 pwInput：页码
  const pwInput = await page.locator('input[type="password"]').first()
  // 调用后端接口：await pwInput.fill('Admin@12345')，获取或写入真实数据
  await pwInput.fill('Admin@12345')
  // 声明 btn：名称、页码
  const btn = page.getByRole('button', { name: /登录|sign in|login/i }).first()
  // 调用后端接口：await btn.click()，获取或写入真实数据
  await btn.click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  // 处理log('LOGIN OK')
  log('LOGIN OK')

  // 1) 对齐页：new 占比下降（存量候选）
  const align = await page.evaluate(async () => {
    // 声明 t：会话存储
    const t = sessionStorage.getItem('dkg.access') || ''
    // 声明 r：术语对齐、分页上限、运行术语库、后端接口客户端
    const r = await fetch('/api/v1/documents/1/term-alignment?limit=1000', {
      // 处理请求头
      headers: { Authorization: `Bearer ${t}` },
    })
    // 声明 j：保存当前计算或界面状态
    const j = await r.json()
    // 声明 数据条目：数据条目
    const items = j?.data?.items || []
    // 声明 counts：保存当前计算或界面状态
    const counts = {}
    // 遍历处理：数据条目，逐项生成或校验结果
    for (const it of items) counts[it.matchType] = (counts[it.matchType] || 0) + 1
    // 返回数据条目、总条数，交付给调用方或渲染层
    return { total: items.length, counts }
  // 处理总条数
  }).catch(() => ({ total: 0, counts: {} }))
  // 处理JSON 编解码
  log('ALIGN', JSON.stringify(align))
  // 声明 newRatio：总条数
  const newRatio = align.total ? (align.counts.new || 0) / align.total : 1
  // 处理checks.alignmentNewRatioDown = newRatio < 0.75
  checks.alignmentNewRatioDown = newRatio < 0.75
  // 处理checks.alignmentHasExisting = (align.counts.existing || 0) > 0
  checks.alignmentHasExisting = (align.counts.existing || 0) > 0

  // 2) 图谱页：弱关系开关存在 + 边数分级
  await page.goto(`${BASE}/graph`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(800)
  // 声明 weakToggle：页码
  const weakToggle = page.locator('input[type="checkbox"]')
  // 处理checks.weakTogglePresent = await weakToggle.count() > 0
  checks.weakTogglePresent = await weakToggle.count() > 0
  // 声明 fetchEdgeCount：页码
  const fetchEdgeCount = (weak) => page.evaluate(async (w) => {
    // 声明 t：会话存储
    const t = sessionStorage.getItem('dkg.access') || ''
    // 声明 r：图谱、后端接口客户端
    const r = await fetch(`/api/v1/graph?maxNodes=400&showWeak=${w}`, {
      // 处理请求头
      headers: { Authorization: `Bearer ${t}` },
    })
    // 声明 j：保存当前计算或界面状态
    const j = await r.json()
    // 返回return (j?.data?.edges || []).length，交付给调用方或渲染层
    return (j?.data?.edges || []).length
  // 处理}, weak)
  }, weak)
  // 声明 defaultEdges：保存当前计算或界面状态
  const defaultEdges = await fetchEdgeCount(false)
  // 处理log('GRAPH default edges', defaultEdges)
  log('GRAPH default edges', defaultEdges)
  // 处理checks.defaultEdgesReasonable = defaultEdges > 0 && defaultEdges
  checks.defaultEdgesReasonable = defaultEdges > 0 && defaultEdges < 2000
  // 条件分支：if (await weakToggle.count() > 0) {，按判定结果选择执行路径
  if (await weakToggle.count() > 0) {
    // 调用后端接口：await weakToggle.first().check()，获取或写入真实数据
    await weakToggle.first().check()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(1200)
    // 声明 weakEdges：保存当前计算或界面状态
    const weakEdges = await fetchEdgeCount(true)
    // 处理log('GRAPH weak edges', weakEdges)
    log('GRAPH weak edges', weakEdges)
    // 处理checks.weakToggleAddsEdges = weakEdges > defaultEdges
    checks.weakToggleAddsEdges = weakEdges > defaultEdges
  }

  // 3) 术语页：本体覆盖率（通过 API）
  const ontology = await page.evaluate(async () => {
    // 声明 t：会话存储
    const t = sessionStorage.getItem('dkg.access') || ''
    // 声明 r：分页上限、后端接口客户端
    const r = await fetch('/api/v1/ontology/nodes?limit=1', {
      // 处理请求头
      headers: { Authorization: `Bearer ${t}` },
    })
    // 声明 j：保存当前计算或界面状态
    const j = await r.json()
    // 返回总条数，交付给调用方或渲染层
    return { total: j?.data?.total || 0 }
  // 处理总条数
  }).catch(() => ({ total: 0 }))
  // 处理总条数
  log('ONTOLOGY nodes', ontology.total)
  // 处理总条数
  checks.ontologyNodesPresent = ontology.total > 0

  // 处理checks.noJsErrors = errors.length === 0
  checks.noJsErrors = errors.length === 0

  // 截图
  const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots', 'precision')
  // 处理fs.mkdirSync(outDir, { recursive: true })
  fs.mkdirSync(outDir, { recursive: true })
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'graph.png'), fullPage: true })

  // 处理log('\n=== CHECKS ===')
  log('\n=== CHECKS ===')
  // 组件状态：对象工具，状态变化触发界面重绘
  for (const [k, v] of Object.entries(checks)) log(`${v ? 'PASS' : 'FAIL'} ${k}`)
  // 条件分支：if (errors.length) log('JS ERRORS:', errors.slice(0, 5).join，按判定结果选择执行路径
  if (errors.length) log('JS ERRORS:', errors.slice(0, 5).join(' | '))
  // 输出报告
  const report = `<!doctype html><html lang="zh"><meta charset="utf-8"><title>精准度底座验收</title>
<style>body{font-family:system-ui;background:#0d1117;color:#c9d1d9;padding:32px;max-width:900px;margin:auto}
h1{color:#58a6ff}table{border-collapse:collapse;width:100%;margin:20px 0}td,th{border:1px solid #30363d;padding:8px 12px;text-align:left}
.pass{color:#3fb950}.fail{color:#f85149}code{background:#161b22;padding:2px 6px;border-radius:4px}</style>
<h1>精准度底座验收报告</h1><p>四环节修复的界面级验收 + 无 JS 错误。</p>
<table><tr><th>检查项</th><th>结果</th></tr>${Object.entries(checks).map(([k,v])=>
`<tr><td>${k}</td><td class="${v?'pass':'fail'}">${v?'PASS':'FAIL'}</td></tr>`).join('')}</table>
<h2>实测数据</h2><ul>
<li>对齐存量候选：${align.total} 条，分布 <code>${JSON.stringify(align.counts)}</code>，new 占比 ${(newRatio*100).toFixed(1)}%</li>
<li>图谱默认边 ${defaultEdges} / 弱关系开启后 ${checks.weakToggleAddsEdges ? '增加' : '未变'}</li>
<li>本体节点 ${ontology.total} 个</li>
<li>JS 错误 ${errors.length} 条</li></ul></html>`
  // 处理fs.writeFileSync(path.join(outDir, 'index.html'), report, 'utf-8
  fs.writeFileSync(path.join(outDir, 'index.html'), report, 'utf-8')
  // 处理log(`\n报告: ${path.join(outDir, 'index.html')}`)
  log(`\n报告: ${path.join(outDir, 'index.html')}`)
  // 条件分支：对象工具，按判定结果选择执行路径
  if (Object.values(checks).some(v => !v)) process.exitCode = 1
// 处理} catch (e) {
} catch (e) {
  // 处理log('ERROR', e)
  log('ERROR', e)
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally {
} finally {
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
