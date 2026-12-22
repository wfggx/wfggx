/**
 * 端到端真实演练：以文档管理中的 ADRP 1-03 条令为唯一样例，
 * 按系统功能主链逐步操作，填充/查看真实数据，逐步截图并输出证据报告。
 *
 * 运行：node scripts/real-run-walkthrough.mjs [baseUrl]
 * 截图：frontend/.e2e-shots/real-run/
 * 报告：frontend/.e2e-shots/real-run/report.json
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
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve(SCRIPT_DIR, '..', '.e2e-shots', 'real-run')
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
const ctx = await browser.newContext({ viewport: { width: 1440, height: 960 }, deviceScaleFactor: 1 })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(`[console] ${m.text().slice(0, 180)}`) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(`[pageerror] ${String(e).slice(0, 180)}`))
// 声明 log：控制台输出
const log = (...a) => console.log(...a)

// 声明 report：日期时间
const report = { startedAt: new Date().toISOString(), steps: [], errors }
// 声明 stepNo：保存当前计算或界面状态
let stepNo = 0
// 定义处理逻辑：函数要素、名称，封装可复用行为
async function shot(name, note) {
  // 处理stepNo += 1
  stepNo += 1
  // 声明 file：字符串工具、名称
  const file = `${String(stepNo).padStart(2, '0')}-${name}.png`
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, file), fullPage: true })
  // 声明 text：浏览器文档对象、页码、请求体
  const text = (await page.evaluate(() => document.body.innerText || '')).replace(/\s+/g, ' ')
  // 声明 entry：名称、页码
  const entry = { step: stepNo, name, file, note: note || '', url: page.url(), textHead: text.slice(0, 500) }
  // 处理report.steps.push(entry)
  report.steps.push(entry)
  // 处理名称
  log(`  [shot ${stepNo}] ${name} — ${note || ''}`)
  // 返回return entry，交付给调用方或渲染层
  return entry
}
// 定义处理逻辑：函数要素，封装可复用行为
async function goto(route) {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle', timeout: 30000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
}
// 定义处理逻辑：函数要素，封装可复用行为
async function grab(sel, prop = 'innerText') {
  // 返回页码，交付给调用方或渲染层
  return await page.locator(sel).first().evaluate((el, p) => el[p], prop).catch(() => '')
}
// 定义处理逻辑：函数要素，封装可复用行为
async function selectByText(sel, text) {
  // 声明 val：页码
  const val = await page.locator(sel).first().evaluate((el, t) => {
    // 声明 opt：保存当前计算或界面状态
    const opt = [...el.options].find(o => (o.textContent || '').includes(t))
    // 返回return opt ? opt.value : ''，交付给调用方或渲染层
    return opt ? opt.value : ''
  // 处理}, text)
  }, text)
  // 条件分支：页码，按判定结果选择执行路径
  if (val) await page.locator(sel).first().selectOption(val)
  // 返回return val，交付给调用方或渲染层
  return val
}

// 异常保护：try {，避免界面崩溃
try {
  // ---------- 登录 ----------
  await goto('/login')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  // 处理log('LOGIN OK\n')
  log('LOGIN OK\n')

  // ---------- 段1 文档管理：定位条令 + 段落 + 属性 ----------
  log('=== 段1 文档管理 ===')
  // 调用后端接口：await goto('/documents')，获取或写入真实数据
  await goto('/documents')
  // 调用后端接口：await shot('docs-list', '文档列表，定位 ADRP 1-03 条令')，获取或写入真实数据
  await shot('docs-list', '文档列表，定位 ADRP 1-03 条令')
  // 选中 ADRP 1-03 行，查看段落
  await page.locator('.data-table tbody tr', { hasText: 'ADRP 1-03' }).locator('a').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 paraSample：页码
  const paraSample = await page.evaluate(() => {
    // 声明 rows：浏览器文档对象
    const rows = [...document.querySelectorAll('.card .spread.text-sm')]
    // 遍历处理：return rows.slice(0, 3).map(r => (r.innerText || '').replace，逐项生成或校验结果
    return rows.slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 110))
  })
  // 处理report.docParagraphs = paraSample
  report.docParagraphs = paraSample
  // 调用后端接口：await shot('docs-paragraphs', `段落浏览，原文锚点：${paraSample[0] || ，获取或写入真实数据
  await shot('docs-paragraphs', `段落浏览，原文锚点：${paraSample[0] || ''}`)
  // 管理属性
  await page.getByRole('button', { name: /管理属性/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 调用后端接口：await shot('docs-attributes', '文档管理属性（文号/密级/发布机构）')，获取或写入真实数据
  await shot('docs-attributes', '文档管理属性（文号/密级/发布机构）')
  // 处理log('')
  log('')

  // ---------- 段4 术语对齐：选文档 → 分析 → 裁定 ----------
  log('=== 段4 术语对齐 ===')
  // 调用后端接口：术语对齐，获取或写入真实数据
  await goto('/alignment')
  // 调用后端接口：await selectByText('select', 'ADRP 1-03')，获取或写入真实数据
  await selectByText('select', 'ADRP 1-03')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 调用后端接口：术语对齐，获取或写入真实数据
  await shot('alignment-before', '选择 ADRP 1-03 文档，查看对齐候选')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /分析对齐/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(2500)
  // 声明 alignRows：页码
  const alignRows = await page.locator('.data-table tbody tr').count()
  // 声明 alignSample：页码
  const alignSample = await page.evaluate(() => {
    // 声明 rows：浏览器文档对象
    const rows = [...document.querySelectorAll('.data-table tbody tr')]
    // 遍历处理：return rows.slice(0, 3).map(r => (r.innerText || '').replace，逐项生成或校验结果
    return rows.slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 130))
  })
  // 处理术语对齐
  report.alignment = { rows: alignRows, sample: alignSample }
  // 调用后端接口：术语对齐，获取或写入真实数据
  await shot('alignment-after', `分析对齐完成，候选 ${alignRows} 条`)
  // 处理log('')
  log('')

  // ---------- 段5 要素抽取：定向抽取 ----------
  log('=== 段5 要素抽取 ===')
  // 调用后端接口：要素抽取，获取或写入真实数据
  await goto('/extraction')
  // 调用后端接口：await selectByText('select', 'ADRP 1-03')，获取或写入真实数据
  await selectByText('select', 'ADRP 1-03')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /术语定向抽取/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /^术语抽取$/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(3500)
  // 声明 termJobInfo：页码
  const termJobInfo = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 声明 m：保存当前计算或界面状态
    const m = t.match(/术语抽取候选（(\d+)）/)
    // 声明 sample：浏览器文档对象
    const sample = [...document.querySelectorAll('.data-table tbody tr')]
      // 遍历处理：.slice(0, 2).map(r => (r.innerText || '').replace(/\s+/g, ' ，逐项生成或校验结果
      .slice(0, 2).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 100))
    // 返回return { doneText: m ? `候选 ${m[1]} 条` : '抽取已提交', sample, has，交付给调用方或渲染层
    return { doneText: m ? `候选 ${m[1]} 条` : '抽取已提交', sample, hasSave: t.includes('保存进知识实例') }
  })
  // 处理要素抽取
  report.extraction = termJobInfo
  // 调用后端接口：要素抽取，获取或写入真实数据
  await shot('extraction', `术语定向抽取：${termJobInfo.doneText}；样例 ${termJobInfo.sample?.[0] || ''}`)
  // 处理log('')
  log('')

  // ---------- 段7 复核队列：采纳真实候选 ----------
  log('=== 段7 复核队列 ===')
  // 调用后端接口：复核，获取或写入真实数据
  await goto('/review')
  // 声明 beforeQueue：标题
  const beforeQueue = await grab('.card-title.spread span').catch(() => '')
  // 调用后端接口：复核，获取或写入真实数据
  await shot('review-before', '复核队列：待决策候选与原文证据')
  // 声明 adoptBtn：名称、页码
  const adoptBtn = page.getByRole('button', { name: /采纳为实例/ }).first()
  // 条件分支：if (await adoptBtn.count()) {，按判定结果选择执行路径
  if (await adoptBtn.count()) {
    // 调用后端接口：await adoptBtn.click()，获取或写入真实数据
    await adoptBtn.click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(1500)
    // 调用后端接口：复核，获取或写入真实数据
    await shot('review-adopted', '采纳一条真实候选为知识实例')
  }
  // 处理log('')
  log('')

  // ---------- 段8 知识实例：查看 + 修订 ----------
  log('=== 段8 知识实例 ===')
  // 调用后端接口：await goto('/instances')，获取或写入真实数据
  await goto('/instances')
  // 声明 instSample：页码
  const instSample = await page.evaluate(() => {
    // 声明 rows：浏览器文档对象
    const rows = [...document.querySelectorAll('.data-table tbody tr')]
    // 遍历处理：return rows.slice(0, 3).map(r => (r.innerText || '').replace，逐项生成或校验结果
    return rows.slice(0, 3).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 110))
  })
  // 处理report.instances = instSample
  report.instances = instSample
  // 调用后端接口：await shot('instances', `实例列表（228）：${instSample[0] || ''}`)，获取或写入真实数据
  await shot('instances', `实例列表（228）：${instSample[0] || ''}`)
  // 点第一条实例标签看详情
  await page.locator('.data-table tbody tr').first().locator('a').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 调用后端接口：知识实例，获取或写入真实数据
  await shot('instance-detail', '实例详情：原文证据与生命周期')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /人工修订归属/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 调用后端接口：知识实例，获取或写入真实数据
  await shot('instance-edit', '实例人工修订归属（领域/类型/链路）')
  // 处理log('')
  log('')

  // ---------- 任务领域本体：ART 任务树 + 覆盖核对 ----------
  log('=== 任务领域本体 ===')
  // 调用后端接口：任务要素，获取或写入真实数据
  await goto('/task-ontology')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('input[placeholder="任务码或中英文名称"]').fill('1.1.1')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.data-table tbody tr').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /核对覆盖/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 coverText：页码
  const coverText = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 声明 all：保存当前计算或界面状态
    const all = t.match(/覆盖率\s*\d+%/g) || []
    // 返回return all[all.length - 1] || ''，交付给调用方或渲染层
    return all[all.length - 1] || ''
  })
  // 处理report.taskOntology = { coverage: coverText }
  report.taskOntology = { coverage: coverText }
  // 调用后端接口：任务要素，获取或写入真实数据
  await shot('task-ontology', `ART 1.1.1 任务详情与七要素覆盖核对：${coverText}`)
  // 处理log('')
  log('')

  // ---------- 段6 视图矩阵：选 OV 视角 + 打开一个流程视图 ----------
  log('=== 段6 视图矩阵 ===')
  // 调用后端接口：await goto('/views')，获取或写入真实数据
  await goto('/views')
  // 调用后端接口：矩阵，获取或写入真实数据
  await shot('views-matrix', 'DoDAF 52 视图矩阵（8 视角）')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /OV · 作战视角/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 调用后端接口：await shot('views-ov', 'OV 作战视角筛选')，获取或写入真实数据
  await shot('views-ov', 'OV 作战视角筛选')
  // 打开一个视图（OV-6c 序列图）
  const ov6c = page.locator('.data-table tbody tr', { hasText: 'OV-6c' }).locator('a').first()
  // 条件分支：if (await ov6c.count()) {，按判定结果选择执行路径
  if (await ov6c.count()) {
    // 调用后端接口：await ov6c.click()，获取或写入真实数据
    await ov6c.click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(900)
    // 调用后端接口：视图，获取或写入真实数据
    await shot('view-ov6c', 'OV-6c 序列图：动态流转展示')
  }
  // 处理log('')
  log('')

  // ---------- 图谱：力导向 + 裁剪 ----------
  log('=== 全要素语义网 ===')
  // 调用后端接口：图谱，获取或写入真实数据
  await goto('/graph')
  // 调用后端接口：图谱，获取或写入真实数据
  await shot('graph-default', '全要素语义网默认视图')
  // 声明 styleSel：页码
  const styleSel = page.locator('select').filter({ hasText: '力导向' }).first()
  // 条件分支：if (await styleSel.count()) {，按判定结果选择执行路径
  if (await styleSel.count()) {
    // 调用后端接口：中文字段标签映射，获取或写入真实数据
    await styleSel.selectOption({ label: '力导向' })
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(1000)
    // 调用后端接口：图谱，获取或写入真实数据
    await shot('graph-force', '力导向布局')
  }
  // 处理log('')
  log('')

  // ---------- 影响分析：选实例 → 分析 ----------
  log('=== 影响分析 ===')
  // 调用后端接口：影响分析，获取或写入真实数据
  await goto('/impact')
  // 声明 impactSelects：页码
  const impactSelects = page.locator('select')
  // 调用后端接口：await impactSelects.nth(1).selectOption({ index: 1 })，获取或写入真实数据
  await impactSelects.nth(1).selectOption({ index: 1 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /分析影响/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 impactText：页码
  const impactText = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 返回return t.slice(t.indexOf('分析影响') + 4, t.indexOf('分析影响') + 26，交付给调用方或渲染层
    return t.slice(t.indexOf('分析影响') + 4, t.indexOf('分析影响') + 260)
  })
  // 处理影响分析
  report.impact = impactText
  // 调用后端接口：影响分析，获取或写入真实数据
  await shot('impact', `影响分析结果：${impactText.slice(0, 90)}`)
  // 处理log('')
  log('')

  // ---------- 裁剪包：创建一个真实裁剪包 ----------
  log('=== 裁剪包 ===')
  // 调用后端接口：await goto('/subsets')，获取或写入真实数据
  await goto('/subsets')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('input[placeholder="可选"]').fill('ADRP1-03-公开版演练')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /预览裁剪范围/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 调用后端接口：await shot('subsets-preview', '裁剪包预览：按密级筛选范围')，获取或写入真实数据
  await shot('subsets-preview', '裁剪包预览：按密级筛选范围')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /创建裁剪包/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 调用后端接口：await shot('subsets-created', '裁剪包已创建')，获取或写入真实数据
  await shot('subsets-created', '裁剪包已创建')
  // 处理log('')
  log('')

  // ---------- 上线验收 ----------
  log('=== 上线验收 ===')
  // 调用后端接口：上线验收，获取或写入真实数据
  await goto('/acceptance')
  // 调用后端接口：上线验收，获取或写入真实数据
  await shot('acceptance', '上线验收 Go/No-Go 门禁')

  // 处理日期时间
  report.finishedAt = new Date().toISOString()
  // 处理report.ok = true
  report.ok = true
  // 处理log('\n=== 演练完成 ===')
  log('\n=== 演练完成 ===')
  // 处理log(`共 ${report.steps.length} 步截图，JS 错误 ${errors.length} 条`)
  log(`共 ${report.steps.length} 步截图，JS 错误 ${errors.length} 条`)
// 处理} catch (e) {
} catch (e) {
  // 处理report.ok = false
  report.ok = false
  // 处理字符串工具
  report.fatal = String(e)
  // 处理log('FATAL', e)
  log('FATAL', e)
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally {
} finally {
  // 处理JSON 编解码
  fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(report, null, 2))
  // 处理log('报告已写入', path.join(OUT, 'report.json'))
  log('报告已写入', path.join(OUT, 'report.json'))
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
