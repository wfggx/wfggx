/**
 * 精准度底座验收：验证四环节修复在真实界面生效 + 无 JS 错误。
 * 运行：node scripts/precision-check.mjs [baseUrl]
 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('pageerror', e => errors.push(String(e)))
const log = (...a) => console.log(...a)

const checks = {}
try {
  // 登录
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  const userInput = await page.locator('input').first()
  await userInput.fill('admin')
  const pwInput = await page.locator('input[type="password"]').first()
  await pwInput.fill('Admin@12345')
  const btn = page.getByRole('button', { name: /登录|sign in|login/i }).first()
  await btn.click()
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  log('LOGIN OK')

  // 1) 对齐页：new 占比下降（存量候选）
  const align = await page.evaluate(async () => {
    const t = sessionStorage.getItem('dkg.access') || ''
    const r = await fetch('/api/v1/documents/1/term-alignment?limit=1000', {
      headers: { Authorization: `Bearer ${t}` },
    })
    const j = await r.json()
    const items = j?.data?.items || []
    const counts = {}
    for (const it of items) counts[it.matchType] = (counts[it.matchType] || 0) + 1
    return { total: items.length, counts }
  }).catch(() => ({ total: 0, counts: {} }))
  log('ALIGN', JSON.stringify(align))
  const newRatio = align.total ? (align.counts.new || 0) / align.total : 1
  checks.alignmentNewRatioDown = newRatio < 0.75
  checks.alignmentHasExisting = (align.counts.existing || 0) > 0

  // 2) 图谱页：弱关系开关存在 + 边数分级
  await page.goto(`${BASE}/graph`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(800)
  const weakToggle = page.locator('input[type="checkbox"]')
  checks.weakTogglePresent = await weakToggle.count() > 0
  const fetchEdgeCount = (weak) => page.evaluate(async (w) => {
    const t = sessionStorage.getItem('dkg.access') || ''
    const r = await fetch(`/api/v1/graph?maxNodes=400&showWeak=${w}`, {
      headers: { Authorization: `Bearer ${t}` },
    })
    const j = await r.json()
    return (j?.data?.edges || []).length
  }, weak)
  const defaultEdges = await fetchEdgeCount(false)
  log('GRAPH default edges', defaultEdges)
  checks.defaultEdgesReasonable = defaultEdges > 0 && defaultEdges < 2000
  if (await weakToggle.count() > 0) {
    await weakToggle.first().check()
    await page.waitForTimeout(1200)
    const weakEdges = await fetchEdgeCount(true)
    log('GRAPH weak edges', weakEdges)
    checks.weakToggleAddsEdges = weakEdges > defaultEdges
  }

  // 3) 术语页：本体覆盖率（通过 API）
  const ontology = await page.evaluate(async () => {
    const t = sessionStorage.getItem('dkg.access') || ''
    const r = await fetch('/api/v1/ontology/nodes?limit=1', {
      headers: { Authorization: `Bearer ${t}` },
    })
    const j = await r.json()
    return { total: j?.data?.total || 0 }
  }).catch(() => ({ total: 0 }))
  log('ONTOLOGY nodes', ontology.total)
  checks.ontologyNodesPresent = ontology.total > 0

  checks.noJsErrors = errors.length === 0

  // 截图
  const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots', 'precision')
  fs.mkdirSync(outDir, { recursive: true })
  await page.screenshot({ path: path.join(outDir, 'graph.png'), fullPage: true })

  log('\n=== CHECKS ===')
  for (const [k, v] of Object.entries(checks)) log(`${v ? 'PASS' : 'FAIL'} ${k}`)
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
  fs.writeFileSync(path.join(outDir, 'index.html'), report, 'utf-8')
  log(`\n报告: ${path.join(outDir, 'index.html')}`)
  if (Object.values(checks).some(v => !v)) process.exitCode = 1
} catch (e) {
  log('ERROR', e)
  process.exitCode = 1
} finally {
  await browser.close()
}
