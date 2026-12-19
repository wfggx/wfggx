/**
 * ATP 3-21.21 条令真实演练：展示第二本条令导入解析后的真实数据在界面上的效果。
 * 运行：node scripts/atp-walkthrough.mjs
 * 截图：frontend/.e2e-shots/atp-run/
 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
const OUT = path.resolve(SCRIPT_DIR, '..', '.e2e-shots', 'atp-run')
fs.mkdirSync(OUT, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1440, height: 960 } })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text().slice(0, 160)) })
page.on('pageerror', e => errors.push(String(e).slice(0, 160)))
const log = (...a) => console.log(...a)
const report = { steps: [], errors }
let n = 0
async function shot(name, note) {
  n += 1
  const file = `${String(n).padStart(2, '0')}-${name}.png`
  await page.screenshot({ path: path.join(OUT, file), fullPage: true })
  const text = (await page.evaluate(() => document.body.innerText || '')).replace(/\s+/g, ' ')
  report.steps.push({ step: n, name, file, note, url: page.url(), head: text.slice(0, 420) })
  log(`  [shot ${n}] ${name} — ${note}`)
}
async function goto(route) {
  await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle', timeout: 30000 })
  await page.waitForTimeout(500)
}
try {
  await goto('/login')
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  log('LOGIN OK\n')

  // 概览
  log('=== 概览 ===')
  await goto('/')
  await shot('dashboard', '工作台：文档3/实例456')

  // 文档管理：ATP 文档
  log('=== 文档管理 ===')
  await goto('/documents')
  await page.locator('.data-table tbody tr', { hasText: 'ATP 3-21.21' }).locator('a').first().click()
  await page.waitForTimeout(800)
  const atpPara = await page.evaluate(() => [...document.querySelectorAll('.card .spread.text-sm')].slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 100)))
  report.atpParagraphs = atpPara
  await shot('documents-atp', `ATP 3-21.21 段落：${atpPara[0] || ''}`)

  // 术语对齐：选 ATP
  log('=== 术语对齐 ===')
  await goto('/alignment')
  await page.locator('select').first().evaluate((el) => {
    const opt = [...el.options].find(o => (o.textContent || '').includes('ATP 3-21.21'))
    if (opt) { el.value = opt.value; el.dispatchEvent(new Event('change', { bubbles: true })) }
  })
  await page.waitForTimeout(900)
  const alignInfo = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    const m = t.match(/共\s*(\d+)\s*条候选/)
    const rows = [...document.querySelectorAll('.data-table tbody tr')].slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 110))
    return { total: m ? m[1] : '?', rows }
  })
  report.alignment = alignInfo
  await shot('alignment-atp', `ATP 对齐候选 ${alignInfo.total} 条：${alignInfo.rows[0] || ''}`)

  // 实例：ATP 新实例
  log('=== 知识实例 ===')
  await goto('/instances')
  const instInfo = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    const m = t.match(/实例（(\d+)）/)
    return { total: m ? m[1] : '?', head: t.slice(t.indexOf('实例（'), t.indexOf('实例（') + 160) }
  })
  report.instances = instInfo
  await shot('instances-atp', `实例总数 ${instInfo.total}`)

  // 图谱：含 ATP 新实例
  log('=== 图谱 ===')
  await goto('/graph')
  const graphInfo = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    const m = t.match(/基础本体\s*(\d+)\s*领域任务\s*(\d+)\s*实例\s*(\d+)\s*术语\s*(\d+)\s*关系边\s*(\d+)/)
    return m ? { ontology: m[1], tasks: m[2], instances: m[3], terms: m[4], edges: m[5] } : t.slice(0, 200)
  })
  report.graph = graphInfo
  await shot('graph-atp', `图谱规模：实例 ${JSON.stringify(graphInfo)}`)

  // 视图矩阵
  log('=== 视图 ===')
  await goto('/views')
  await shot('views-atp', '52 视图矩阵（含 ATP 实例投影）')

  // 上线验收
  log('=== 验收 ===')
  await goto('/acceptance')
  const accInfo = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    const m = t.match(/通过\s*(\d+)\s*\/\s*(\d+)\s*项门禁/)
    const full = t.match(/四维归属完整率[^\n]{0,60}/)
    return { gate: m ? `${m[1]}/${m[2]}` : '?', dim: full ? full[0].slice(0, 70) : '' }
  })
  report.acceptance = accInfo
  await shot('acceptance-atp', `门禁 ${accInfo.gate}：${accInfo.dim}`)

  report.ok = true
  log('\n=== ATP 演练完成 ===', `共 ${report.steps.length} 步，JS 错误 ${errors.length}`)
} catch (e) {
  report.ok = false; report.fatal = String(e); log('FATAL', e); process.exitCode = 1
} finally {
  fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(report, null, 2))
  await browser.close()
}
