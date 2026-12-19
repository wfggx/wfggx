/**
 * 端到端真实演练：以文档管理中的 ADRP 1-03 条令为唯一样例，
 * 按系统功能主链逐步操作，填充/查看真实数据，逐步截图并输出证据报告。
 *
 * 运行：node scripts/real-run-walkthrough.mjs [baseUrl]
 * 截图：frontend/.e2e-shots/real-run/
 * 报告：frontend/.e2e-shots/real-run/report.json
 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
const OUT = path.resolve(SCRIPT_DIR, '..', '.e2e-shots', 'real-run')
fs.mkdirSync(OUT, { recursive: true })

const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1440, height: 960 }, deviceScaleFactor: 1 })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push(`[console] ${m.text().slice(0, 180)}`) })
page.on('pageerror', e => errors.push(`[pageerror] ${String(e).slice(0, 180)}`))
const log = (...a) => console.log(...a)

const report = { startedAt: new Date().toISOString(), steps: [], errors }
let stepNo = 0
async function shot(name, note) {
  stepNo += 1
  const file = `${String(stepNo).padStart(2, '0')}-${name}.png`
  await page.screenshot({ path: path.join(OUT, file), fullPage: true })
  const text = (await page.evaluate(() => document.body.innerText || '')).replace(/\s+/g, ' ')
  const entry = { step: stepNo, name, file, note: note || '', url: page.url(), textHead: text.slice(0, 500) }
  report.steps.push(entry)
  log(`  [shot ${stepNo}] ${name} — ${note || ''}`)
  return entry
}
async function goto(route) {
  await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle', timeout: 30000 })
  await page.waitForTimeout(400)
}
async function grab(sel, prop = 'innerText') {
  return await page.locator(sel).first().evaluate((el, p) => el[p], prop).catch(() => '')
}
async function selectByText(sel, text) {
  const val = await page.locator(sel).first().evaluate((el, t) => {
    const opt = [...el.options].find(o => (o.textContent || '').includes(t))
    return opt ? opt.value : ''
  }, text)
  if (val) await page.locator(sel).first().selectOption(val)
  return val
}

try {
  // ---------- 登录 ----------
  await goto('/login')
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  log('LOGIN OK\n')

  // ---------- 段1 文档管理：定位条令 + 段落 + 属性 ----------
  log('=== 段1 文档管理 ===')
  await goto('/documents')
  await shot('docs-list', '文档列表，定位 ADRP 1-03 条令')
  // 选中 ADRP 1-03 行，查看段落
  await page.locator('.data-table tbody tr', { hasText: 'ADRP 1-03' }).locator('a').first().click()
  await page.waitForTimeout(900)
  const paraSample = await page.evaluate(() => {
    const rows = [...document.querySelectorAll('.card .spread.text-sm')]
    return rows.slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 110))
  })
  report.docParagraphs = paraSample
  await shot('docs-paragraphs', `段落浏览，原文锚点：${paraSample[0] || ''}`)
  // 管理属性
  await page.getByRole('button', { name: /管理属性/ }).click()
  await page.waitForTimeout(600)
  await shot('docs-attributes', '文档管理属性（文号/密级/发布机构）')
  log('')

  // ---------- 段4 术语对齐：选文档 → 分析 → 裁定 ----------
  log('=== 段4 术语对齐 ===')
  await goto('/alignment')
  await selectByText('select', 'ADRP 1-03')
  await page.waitForTimeout(700)
  await shot('alignment-before', '选择 ADRP 1-03 文档，查看对齐候选')
  await page.getByRole('button', { name: /分析对齐/ }).click()
  await page.waitForTimeout(2500)
  const alignRows = await page.locator('.data-table tbody tr').count()
  const alignSample = await page.evaluate(() => {
    const rows = [...document.querySelectorAll('.data-table tbody tr')]
    return rows.slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 130))
  })
  report.alignment = { rows: alignRows, sample: alignSample }
  await shot('alignment-after', `分析对齐完成，候选 ${alignRows} 条`)
  log('')

  // ---------- 段5 要素抽取：定向抽取 ----------
  log('=== 段5 要素抽取 ===')
  await goto('/extraction')
  await selectByText('select', 'ADRP 1-03')
  await page.getByRole('button', { name: /术语定向抽取/ }).click()
  await page.waitForTimeout(400)
  await page.getByRole('button', { name: /^术语抽取$/ }).click()
  await page.waitForTimeout(3500)
  const termJobInfo = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    const m = t.match(/术语抽取候选（(\d+)）/)
    const sample = [...document.querySelectorAll('.data-table tbody tr')]
      .slice(0, 2).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 100))
    return { doneText: m ? `候选 ${m[1]} 条` : '抽取已提交', sample, hasSave: t.includes('保存进知识实例') }
  })
  report.extraction = termJobInfo
  await shot('extraction', `术语定向抽取：${termJobInfo.doneText}；样例 ${termJobInfo.sample?.[0] || ''}`)
  log('')

  // ---------- 段7 复核队列：采纳真实候选 ----------
  log('=== 段7 复核队列 ===')
  await goto('/review')
  const beforeQueue = await grab('.card-title.spread span').catch(() => '')
  await shot('review-before', '复核队列：待决策候选与原文证据')
  const adoptBtn = page.getByRole('button', { name: /采纳为实例/ }).first()
  if (await adoptBtn.count()) {
    await adoptBtn.click()
    await page.waitForTimeout(1500)
    await shot('review-adopted', '采纳一条真实候选为知识实例')
  }
  log('')

  // ---------- 段8 知识实例：查看 + 修订 ----------
  log('=== 段8 知识实例 ===')
  await goto('/instances')
  const instSample = await page.evaluate(() => {
    const rows = [...document.querySelectorAll('.data-table tbody tr')]
    return rows.slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 110))
  })
  report.instances = instSample
  await shot('instances', `实例列表（228）：${instSample[0] || ''}`)
  // 点第一条实例标签看详情
  await page.locator('.data-table tbody tr').first().locator('a').first().click()
  await page.waitForTimeout(700)
  await shot('instance-detail', '实例详情：原文证据与生命周期')
  await page.getByRole('button', { name: /人工修订归属/ }).click()
  await page.waitForTimeout(500)
  await shot('instance-edit', '实例人工修订归属（领域/类型/链路）')
  log('')

  // ---------- 任务领域本体：ART 任务树 + 覆盖核对 ----------
  log('=== 任务领域本体 ===')
  await goto('/task-ontology')
  await page.locator('input[placeholder="任务码或中英文名称"]').fill('1.1.1')
  await page.waitForTimeout(700)
  await page.locator('.data-table tbody tr').first().click()
  await page.waitForTimeout(600)
  await page.getByRole('button', { name: /核对覆盖/ }).click()
  await page.waitForTimeout(700)
  const coverText = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    const all = t.match(/覆盖率\s*\d+%/g) || []
    return all[all.length - 1] || ''
  })
  report.taskOntology = { coverage: coverText }
  await shot('task-ontology', `ART 1.1.1 任务详情与七要素覆盖核对：${coverText}`)
  log('')

  // ---------- 段6 视图矩阵：选 OV 视角 + 打开一个流程视图 ----------
  log('=== 段6 视图矩阵 ===')
  await goto('/views')
  await shot('views-matrix', 'DoDAF 52 视图矩阵（8 视角）')
  await page.getByRole('button', { name: /OV · 作战视角/ }).click()
  await page.waitForTimeout(500)
  await shot('views-ov', 'OV 作战视角筛选')
  // 打开一个视图（OV-6c 序列图）
  const ov6c = page.locator('.data-table tbody tr', { hasText: 'OV-6c' }).locator('a').first()
  if (await ov6c.count()) {
    await ov6c.click()
    await page.waitForTimeout(900)
    await shot('view-ov6c', 'OV-6c 序列图：动态流转展示')
  }
  log('')

  // ---------- 图谱：力导向 + 裁剪 ----------
  log('=== 全要素语义网 ===')
  await goto('/graph')
  await shot('graph-default', '全要素语义网默认视图')
  const styleSel = page.locator('select').filter({ hasText: '力导向' }).first()
  if (await styleSel.count()) {
    await styleSel.selectOption({ label: '力导向' })
    await page.waitForTimeout(1000)
    await shot('graph-force', '力导向布局')
  }
  log('')

  // ---------- 影响分析：选实例 → 分析 ----------
  log('=== 影响分析 ===')
  await goto('/impact')
  const impactSelects = page.locator('select')
  await impactSelects.nth(1).selectOption({ index: 1 })
  await page.waitForTimeout(400)
  await page.getByRole('button', { name: /分析影响/ }).click()
  await page.waitForTimeout(900)
  const impactText = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    return t.slice(t.indexOf('分析影响') + 4, t.indexOf('分析影响') + 260)
  })
  report.impact = impactText
  await shot('impact', `影响分析结果：${impactText.slice(0, 90)}`)
  log('')

  // ---------- 裁剪包：创建一个真实裁剪包 ----------
  log('=== 裁剪包 ===')
  await goto('/subsets')
  await page.locator('input[placeholder="可选"]').fill('ADRP1-03-公开版演练')
  await page.getByRole('button', { name: /预览裁剪范围/ }).click()
  await page.waitForTimeout(700)
  await shot('subsets-preview', '裁剪包预览：按密级筛选范围')
  await page.getByRole('button', { name: /创建裁剪包/ }).click()
  await page.waitForTimeout(900)
  await shot('subsets-created', '裁剪包已创建')
  log('')

  // ---------- 上线验收 ----------
  log('=== 上线验收 ===')
  await goto('/acceptance')
  await shot('acceptance', '上线验收 Go/No-Go 门禁')

  report.finishedAt = new Date().toISOString()
  report.ok = true
  log('\n=== 演练完成 ===')
  log(`共 ${report.steps.length} 步截图，JS 错误 ${errors.length} 条`)
} catch (e) {
  report.ok = false
  report.fatal = String(e)
  log('FATAL', e)
  process.exitCode = 1
} finally {
  fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(report, null, 2))
  log('报告已写入', path.join(OUT, 'report.json'))
  await browser.close()
}
