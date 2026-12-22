/**
 * 知识治理线真实数据端到端走查（只读代码，不修改产品源码）。
 * 运行：node scripts/walkthrough/pm-governance-walkthrough.mjs [baseUrl]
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
// 声明 SHOT_DIR：保存当前计算或界面状态
const SHOT_DIR = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-governance')
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 处理fs.mkdirSync(SHOT_DIR, { recursive: true })
fs.mkdirSync(SHOT_DIR, { recursive: true })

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
// 声明 logs：后端接口客户端
const logs = { checks: [], consoleErrors: [], pageErrors: [], api: {}, ui: {} }
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') logs.consoleErrors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => logs.pageErrors.push(String(e)))

// 声明 log：结构化载荷、名称
const log = (name, payload) => {
  // 处理结构化载荷、名称、日期时间
  logs.checks.push({ name, payload, ts: new Date().toISOString() })
  // 处理结构化载荷、控制台输出、名称、JSON 编解码
  console.log(name, JSON.stringify(payload))
}
// 声明 shot：名称
const shot = async name => {
  // 声明 p：名称
  const p = path.join(SHOT_DIR, name + '.png')
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: p, fullPage: true })
  // 返回return p，交付给调用方或渲染层
  return p
}
// 声明 后端接口客户端：页码、请求体、后端接口客户端
const api = (pathname, method = 'GET', body) => page.evaluate(async ({ pathname, method, body }) => {
  // 声明 令牌：会话存储、令牌
  const token = sessionStorage.getItem('dkg.access')
  // 声明 res：后端接口客户端
  const res = await fetch('/api/v1' + pathname, {
    // 处理method,
    method,
    // 处理请求头、令牌
    headers: { 'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json' },
    // 处理请求体、JSON 编解码
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  // 声明 env：保存当前计算或界面状态
  let env = null
  try { env = await res.json() } catch { /* ignore */ }
  // 返回状态、编码，交付给调用方或渲染层
  return { status: res.status, code: env?.code, data: env?.data, message: env?.message }
// 处理请求体
}, { pathname, method, body })
// 声明 toastText：保存当前计算或界面状态
const toastText = async () => {
  // 声明 t：轻提示、页码
  const t = page.locator('.toast').last()
  // 返回return await t.count() ? (await t.textContent() || '').trim(，交付给调用方或渲染层
  return await t.count() ? (await t.textContent() || '').trim() : ''
}
// 声明 domSnapshot：页码
const domSnapshot = () => page.evaluate(() => {
  // 声明 text：浏览器文档对象、请求体
  const text = document.body.innerText || ''
  // 声明 rows：浏览器文档对象
  const rows = document.querySelectorAll('.data-table tbody tr').length
  // 声明 pager：DOM 查询、浏览器文档对象
  const pager = document.querySelector('.pager')?.innerText?.replace(/\s+/g, ' ').trim() || ''
  // 声明 srcRows：浏览器文档对象
  const srcRows = [...document.querySelectorAll('.src-row')].map(r => r.innerText.replace(/\s+/g, ' ').trim()).slice(0, 12)
  // 声明 srcDims：浏览器文档对象、标题
  const srcDims = [...document.querySelectorAll('.src-group-title')].map(r => r.innerText.replace(/\s+/g, ' ').trim())
  // 声明 clipped：浏览器文档对象、标题
  const clipped = [...document.querySelectorAll('.data-table td,.stat-value,.card-title')]
    // 处理.filter(el => el.scrollWidth > el.clientWidth + 2 && el.clientWi
    .filter(el => el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0)
    // 遍历处理：.slice(0, 10).map(el => ({ cls: el.className, text: el.inner，逐项生成或校验结果
    .slice(0, 10).map(el => ({ cls: el.className, text: el.innerText.slice(0, 50), sw: el.scrollWidth, cw: el.clientWidth }))
  // 返回return {，交付给调用方或渲染层
  return {
    // 处理rows, pager, srcDims, srcRows,
    rows, pager, srcDims, srcRows,
    // 处理hasNullLiteral: /\bnull\b/i.test(text),
    hasNullLiteral: /\bnull\b/i.test(text),
    // 处理hasUndefined: /\bundefined\b/i.test(text),
    hasUndefined: /\bundefined\b/i.test(text),
    // 处理clipped,
    clipped,
    // 处理textSample: text.replace(/\s+/g, ' ').slice(0, 900),
    textSample: text.replace(/\s+/g, ' ').slice(0, 900),
  }
})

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
  // 处理会话存储、令牌、页码
  log('LOGIN', { url: page.url(), token: !!(await page.evaluate(() => sessionStorage.getItem('dkg.access'))) })

  // ========== 一、术语管理 /terms ==========
  await page.goto(`${BASE}/terms`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')
  // 调用后端接口：分页上限、页码、后端接口客户端，获取或写入真实数据
  logs.api.termsBaseline = await api('/terms?page=1&limit=5')
  // 调用后端接口：分页上限、页码、后端接口客户端，获取或写入真实数据
  logs.api.candidatesBaseline = await api('/terms?workflowStatus=candidate&page=1&limit=10')
  // 处理log('TERMS_LIST', await domSnapshot())
  log('TERMS_LIST', await domSnapshot())
  // 调用后端接口：await shot('terms-list')，获取或写入真实数据
  await shot('terms-list')

  // 搜索命中与空状态
  const searchInput = page.locator('input[placeholder="canonical 或别名"]')
  // 调用后端接口：await searchInput.fill('走查测试术语')，获取或写入真实数据
  await searchInput.fill('走查测试术语')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 处理log('TERMS_SEARCH_HIT', await domSnapshot())
  log('TERMS_SEARCH_HIT', await domSnapshot())
  // 调用后端接口：await shot('terms-search-hit')，获取或写入真实数据
  await shot('terms-search-hit')
  // 调用后端接口：await searchInput.fill('不存在的术语zzz')，获取或写入真实数据
  await searchInput.fill('不存在的术语zzz')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 处理log('TERMS_SEARCH_EMPTY', await domSnapshot())
  log('TERMS_SEARCH_EMPTY', await domSnapshot())
  // 调用后端接口：await shot('terms-search-empty')，获取或写入真实数据
  await shot('terms-search-empty')
  // 调用后端接口：await searchInput.fill('')，获取或写入真实数据
  await searchInput.fill('')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)

  // 分页：切到 10 条/页后翻页
  const termsPager = page.locator('.pager').first()
  // 调用后端接口：await termsPager.locator('select').selectOption('10')，获取或写入真实数据
  await termsPager.locator('select').selectOption('10')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 声明 beforeNext：保存当前计算或界面状态
  const beforeNext = await domSnapshot()
  // 调用后端接口：名称，获取或写入真实数据
  await termsPager.getByRole('button', { name: '下一页' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 声明 afterNext：保存当前计算或界面状态
  const afterNext = await domSnapshot()
  // 处理log('TERMS_PAGINATION', { before: beforeNext.pager, after: after
  log('TERMS_PAGINATION', { before: beforeNext.pager, after: afterNext.pager, rowCounts: [beforeNext.rows, afterNext.rows] })
  // 调用后端接口：await shot('terms-pagination-page2')，获取或写入真实数据
  await shot('terms-pagination-page2')

  // 术语来源面板
  await page.getByRole('button', { name: '来源', exact: true }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.src-panel')
  // 调用后端接口：九维来源契约、后端接口客户端，获取或写入真实数据
  logs.api.termProvenance = await api('/provenance/terms/1')
  // 处理log('TERMS_SOURCE_PANEL', await domSnapshot())
  log('TERMS_SOURCE_PANEL', await domSnapshot())
  // 调用后端接口：await shot('terms-source-panel')，获取或写入真实数据
  await shot('terms-source-panel')
  // 声明 closeSource：名称、页码
  const closeSource = page.getByRole('button', { name: '关闭' })
  // 条件分支：if (await closeSource.count()) await closeSource.last().clic，按判定结果选择执行路径
  if (await closeSource.count()) await closeSource.last().click()

  // 候选修订 + 确认发布
  await page.getByRole('button', { name: /待确认候选/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 candRow：能力、页码
  const candRow = page.locator('.data-table tbody tr').filter({ hasText: 'capability' }).first()
  // 处理log('TERMS_CANDIDATE_LIST', { rowCount: await candRow.count(), s
  log('TERMS_CANDIDATE_LIST', { rowCount: await candRow.count(), snapshot: await domSnapshot() })
  // 调用后端接口：await shot('terms-candidate-list')，获取或写入真实数据
  await shot('terms-candidate-list')
  // 条件分支：if (await candRow.count()) {，按判定结果选择执行路径
  if (await candRow.count()) {
    // 调用后端接口：名称，获取或写入真实数据
    await candRow.getByRole('button', { name: /修订/ }).click()
    // 声明 editCard：页码
    const editCard = page.locator('.card').filter({ hasText: '修订候选' }).last()
    // 声明 inputs：保存当前计算或界面状态
    const inputs = editCard.locator('input.input')
    // 调用后端接口：await inputs.nth(0).fill('能力')，获取或写入真实数据
    await inputs.nth(0).fill('能力')
    // 调用后端接口：能力，获取或写入真实数据
    await inputs.nth(1).fill('capability')
    // 调用后端接口：await inputs.nth(2).fill('Activity')，获取或写入真实数据
    await inputs.nth(2).fill('Activity')
    // 调用后端接口：await inputs.nth(3).fill('候选术语人工修订后确认')，获取或写入真实数据
    await inputs.nth(3).fill('候选术语人工修订后确认')
    // 调用后端接口：await shot('terms-candidate-edit')，获取或写入真实数据
    await shot('terms-candidate-edit')
    // 调用后端接口：名称，获取或写入真实数据
    await editCard.getByRole('button', { name: '保存修订' }).click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(600)
    // 处理分页上限、轻提示、页码、后端接口客户端
    log('TERMS_CANDIDATE_EDIT_SAVE', { toast: await toastText(), api: await api('/terms?workflowStatus=candidate&page=1&limit=10') })
    // 调用后端接口：await shot('terms-candidate-after-edit')，获取或写入真实数据
    await shot('terms-candidate-after-edit')
    // 声明 editedRow：页码
    const editedRow = page.locator('.data-table tbody tr').filter({ hasText: '能力' }).first()
    // 调用后端接口：名称，获取或写入真实数据
    await editedRow.getByRole('button', { name: /确认发布/ }).click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(700)
    // 处理分页上限、轻提示、页码、后端接口客户端
    log('TERMS_CANDIDATE_CONFIRM', { toast: await toastText(), api: await api('/terms?search=%E8%83%BD%E5%8A%9B&page=1&limit=10') })
    // 调用后端接口：await shot('terms-candidate-confirmed')，获取或写入真实数据
    await shot('terms-candidate-confirmed')
  }

  // 未归属术语转本体
  await page.getByRole('button', { name: /术语库/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(300)
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('input[placeholder="canonical 或别名"]').fill('走查测试术语')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 testRow：页码
  const testRow = page.locator('.data-table tbody tr').filter({ hasText: '走查测试术语' }).first()
  // 处理log('TERMS_UNLINKED_ROW', { rowText: await testRow.innerText() }
  log('TERMS_UNLINKED_ROW', { rowText: await testRow.innerText() })
  // 条件分支：名称，按判定结果选择执行路径
  if (await testRow.getByRole('button', { name: /进本体/ }).count()) {
    // 调用后端接口：名称，获取或写入真实数据
    await testRow.getByRole('button', { name: /进本体/ }).click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(700)
    // 处理分页上限、轻提示、页码、后端接口客户端
    log('TERMS_TO_ONTOLOGY', { toast: await toastText(), api: await api('/terms?search=%E8%B5%B0%E6%9F%A5%E6%B5%8B%E8%AF%95%E6%9C%AF%E8%AF%AD&page=1&limit=10') })
  // 处理} else {
  } else {
    // 处理log('TERMS_TO_ONTOLOGY', { skipped: true, rowText: await testRow
    log('TERMS_TO_ONTOLOGY', { skipped: true, rowText: await testRow.innerText() })
  }
  // 调用后端接口：await shot('terms-to-ontology')，获取或写入真实数据
  await shot('terms-to-ontology')

  // 本体节点来源面板
  await page.locator('input[placeholder="canonical 或别名"]').fill('')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /领域本体节点/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.data-table tbody tr').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.src-panel')
  // 调用后端接口：九维来源契约、后端接口客户端，获取或写入真实数据
  logs.api.ontologyProvenance = await api('/provenance/ontology/1')
  // 处理log('ONTOLOGY_SOURCE_PANEL', await domSnapshot())
  log('ONTOLOGY_SOURCE_PANEL', await domSnapshot())
  // 调用后端接口：await shot('ontology-source-panel')，获取或写入真实数据
  await shot('ontology-source-panel')

  // ========== 二、领域本体 /task-ontology ==========
  await page.goto(`${BASE}/task-ontology`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')
  // 调用后端接口：领域来源、后端接口客户端，获取或写入真实数据
  logs.api.domainStats = await api('/domain-ontology/stats')
  // 调用后端接口：领域来源、分页上限、页码、后端接口客户端，获取或写入真实数据
  logs.api.domainTasks = await api('/domain-ontology/tasks?page=1&limit=5')
  // 处理log('DOMAIN_ONTOLOGY_STATS', await domSnapshot())
  log('DOMAIN_ONTOLOGY_STATS', await domSnapshot())
  // 调用后端接口：任务要素，获取或写入真实数据
  await shot('task-ontology-stats')

  // 声明 taskSearch：页码
  const taskSearch = page.locator('input[placeholder="任务码或中英文名称"]')
  // 调用后端接口：await taskSearch.fill('1.1.1')，获取或写入真实数据
  await taskSearch.fill('1.1.1')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理log('DOMAIN_ONTOLOGY_SEARCH', await domSnapshot())
  log('DOMAIN_ONTOLOGY_SEARCH', await domSnapshot())
  // 调用后端接口：任务要素，获取或写入真实数据
  await shot('task-ontology-search')
  // 调用后端接口：await taskSearch.fill('')，获取或写入真实数据
  await taskSearch.fill('')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('select.select').filter({ has: page.locator('option', { hasText: 'L3' }) }).first().selectOption('3')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理log('DOMAIN_ONTOLOGY_LEVEL_FILTER', await domSnapshot())
  log('DOMAIN_ONTOLOGY_LEVEL_FILTER', await domSnapshot())
  // 调用后端接口：任务要素，获取或写入真实数据
  await shot('task-ontology-level-filter')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('select.select').filter({ has: page.locator('option', { hasText: 'L3' }) }).first().selectOption('')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)

  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.data-table tbody tr').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理log('DOMAIN_ONTOLOGY_DETAIL', await domSnapshot())
  log('DOMAIN_ONTOLOGY_DETAIL', await domSnapshot())
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '核对覆盖' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理轻提示
  log('DOMAIN_ONTOLOGY_CHECK', { toast: await toastText(), snapshot: await domSnapshot() })
  // 调用后端接口：任务要素，获取或写入真实数据
  await shot('task-ontology-check')
  // 处理log('DOMAIN_ONTOLOGY_REBUILD_ENTRY', {
  log('DOMAIN_ONTOLOGY_REBUILD_ENTRY', {
    // 处理名称、页码
    rebuildButton: await page.getByRole('button', { name: /重建任务本体/ }).count(),
    // 处理clicked: false,
    clicked: false,
  })

  // ========== 三、知识实例 /instances ==========
  await page.goto(`${BASE}/instances`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')
  // 调用后端接口：分页上限、页码、后端接口客户端，获取或写入真实数据
  logs.api.instancesBaseline = await api('/instances?page=1&limit=5')
  // 处理log('INSTANCES_LIST', await domSnapshot())
  log('INSTANCES_LIST', await domSnapshot())
  // 调用后端接口：await shot('instances-list')，获取或写入真实数据
  await shot('instances-list')

  // 声明 instSearch：页码
  const instSearch = page.locator('input[placeholder="搜索标签…"]')
  // 调用后端接口：await instSearch.fill('战术单位动员')，获取或写入真实数据
  await instSearch.fill('战术单位动员')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理log('INSTANCES_SEARCH', await domSnapshot())
  log('INSTANCES_SEARCH', await domSnapshot())
  // 调用后端接口：await shot('instances-search')，获取或写入真实数据
  await shot('instances-search')
  // 调用后端接口：await instSearch.fill('')，获取或写入真实数据
  await instSearch.fill('')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)

  // 声明 docSelect：页码
  const docSelect = page.locator('select.input').first()
  // 声明 docOptions：保存当前计算或界面状态
  const docOptions = await docSelect.locator('option').allTextContents()
  // 调用后端接口：await docSelect.selectOption({ index: 1 })，获取或写入真实数据
  await docSelect.selectOption({ index: 1 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理log('INSTANCES_DOC_FILTER', { docOptions: docOptions.slice(0, 8)
  log('INSTANCES_DOC_FILTER', { docOptions: docOptions.slice(0, 8), snapshot: await domSnapshot() })
  // 调用后端接口：await shot('instances-doc-filter')，获取或写入真实数据
  await shot('instances-doc-filter')
  // 调用后端接口：await docSelect.selectOption('')，获取或写入真实数据
  await docSelect.selectOption('')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)

  // 打开带文档的实例 #51（搜索后第二行），检查证据与来源
  await instSearch.fill('第1.1条执行战术单位动员')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 instRows：页码
  const instRows = page.locator('.data-table tbody tr')
  // 条件分支：if (await instRows.count() >= 2) {，按判定结果选择执行路径
  if (await instRows.count() >= 2) {
    // 调用后端接口：await instRows.nth(1).locator('a').click()，获取或写入真实数据
    await instRows.nth(1).locator('a').click()
  // 处理} else {
  } else {
    // 调用后端接口：await instRows.first().locator('a').click()，获取或写入真实数据
    await instRows.first().locator('a').click()
  }
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.src-panel')
  // 调用后端接口：九维来源契约、后端接口客户端，获取或写入真实数据
  logs.api.instanceProvenance = await api('/provenance/instances/51')
  // 调用后端接口：证据锚点、后端接口客户端，获取或写入真实数据
  logs.api.instanceEvidence = await api('/instances/51/evidence')
  // 处理log('INSTANCES_DETAIL_EVIDENCE_SOURCE', await domSnapshot())
  log('INSTANCES_DETAIL_EVIDENCE_SOURCE', await domSnapshot())
  // 调用后端接口：证据锚点，获取或写入真实数据
  await shot('instances-detail-evidence-source')

  // 实例人工修订（用 #1，记录前后并供后续 API/DB 校验）
  await instSearch.fill('')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  logs.api.instanceBeforeEdit = await api('/instances/1')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.locator('.data-table tbody tr').first().getByRole('button', { name: /修订/ }).click()
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '人工修订归属' }).click()
  // 声明 editInputs：页码
  const editInputs = page.locator('.card').filter({ hasText: '人工修订' }).last().locator('input.input')
  // 声明 before：后端接口客户端
  const before = logs.api.instanceBeforeEdit.data
  // 调用后端接口：中文字段标签映射，获取或写入真实数据
  await editInputs.nth(0).fill(before.label)
  // 调用后端接口：英文标签、中文字段标签映射，获取或写入真实数据
  await editInputs.nth(1).fill((before.labelEn || before.label) + ' [E2E]')
  // 调用后端接口：领域来源集合，获取或写入真实数据
  await editInputs.nth(2).fill([...(before.domains || []), 'Activity'].join(','))
  // 调用后端接口：await editInputs.nth(3).fill([...(before.tasks || []), '1.1.，获取或写入真实数据
  await editInputs.nth(3).fill([...(before.tasks || []), '1.1.1'].join(','))
  // 调用后端接口：await editInputs.nth(4).fill([...(before.views || []), 'AV-2，获取或写入真实数据
  await editInputs.nth(4).fill([...(before.views || []), 'AV-2'].join(','))
  // 调用后端接口：await shot('instances-edit-form')，获取或写入真实数据
  await shot('instances-edit-form')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '保存修订' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 调用后端接口：后端接口客户端，获取或写入真实数据
  logs.api.instanceAfterEdit = await api('/instances/1')
  // 调用后端接口：轻提示、后端接口客户端，获取或写入真实数据
  log('INSTANCES_EDIT_SAVE', { toast: await toastText(), before, after: logs.api.instanceAfterEdit.data })
  // 调用后端接口：await shot('instances-edit-saved')，获取或写入真实数据
  await shot('instances-edit-saved')

  // 视图矩阵 / 语义网页签可点性
  await page.getByRole('button', { name: /视图矩阵/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 处理log('INSTANCES_MATRIX_TAB', await domSnapshot())
  log('INSTANCES_MATRIX_TAB', await domSnapshot())
  // 调用后端接口：矩阵，获取或写入真实数据
  await shot('instances-matrix-tab')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /语义网/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 处理log('INSTANCES_GRAPH_TAB', await domSnapshot())
  log('INSTANCES_GRAPH_TAB', await domSnapshot())
  // 调用后端接口：图谱，获取或写入真实数据
  await shot('instances-graph-tab')

  // 重复候选：扫描 + 单项忽略决策（不合并）
  await page.getByRole('button', { name: /冲突与重复/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 调用后端接口：分页上限、页码、后端接口客户端，获取或写入真实数据
  logs.api.duplicatesBefore = await api('/instances/duplicates?page=1&limit=100')
  // 处理log('INSTANCES_DUPLICATES_BEFORE', await domSnapshot())
  log('INSTANCES_DUPLICATES_BEFORE', await domSnapshot())
  // 调用后端接口：await shot('instances-duplicates-before')，获取或写入真实数据
  await shot('instances-duplicates-before')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /重新扫描/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 调用后端接口：分页上限、页码、后端接口客户端，获取或写入真实数据
  logs.api.duplicatesAfterScan = await api('/instances/duplicates?page=1&limit=100')
  // 调用后端接口：总条数、轻提示、后端接口客户端，获取或写入真实数据
  log('INSTANCES_DUPLICATES_SCAN', { toast: await toastText(), beforeTotal: logs.api.duplicatesBefore.data?.total, afterTotal: logs.api.duplicatesAfterScan.data?.total })
  // 调用后端接口：await shot('instances-duplicates-after-scan')，获取或写入真实数据
  await shot('instances-duplicates-after-scan')
  // 声明 dupRow：名称、页码
  const dupRow = page.locator('.data-table tbody tr').filter({ has: page.getByRole('button', { name: '忽略' }) }).first()
  // 条件分支：if (await dupRow.count()) {，按判定结果选择执行路径
  if (await dupRow.count()) {
    // 声明 dupText：保存当前计算或界面状态
    const dupText = (await dupRow.innerText()).replace(/\s+/g, ' ').slice(0, 220)
    // 调用后端接口：名称，获取或写入真实数据
    await dupRow.getByRole('button', { name: '忽略' }).click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(600)
    // 调用后端接口：分页上限、页码、后端接口客户端，获取或写入真实数据
    logs.api.duplicateDecision = await api('/instances/duplicates?page=1&limit=100')
    // 调用后端接口：数据条目、轻提示、后端接口客户端，获取或写入真实数据
    log('INSTANCES_DUPLICATE_DECISION', { toast: await toastText(), rowText: dupText, after: logs.api.duplicateDecision.data?.items?.[0] })
  // 处理} else {
  } else {
    // 处理log('INSTANCES_DUPLICATE_DECISION', { skipped: true })
    log('INSTANCES_DUPLICATE_DECISION', { skipped: true })
  }
  // 调用后端接口：await shot('instances-duplicates-after-decision')，获取或写入真实数据
  await shot('instances-duplicates-after-decision')

  // 处理控制台输出、页码
  log('FINAL_ERRORS', { console: logs.consoleErrors.slice(0, 20), page: logs.pageErrors.slice(0, 20) })
// 处理} catch (e) {
} catch (e) {
  // 处理字符串工具
  log('FATAL', { message: String(e), stack: String(e?.stack || '') })
  try { await shot('fatal') } catch { /* ignore */ }
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally {
} finally {
  // 处理JSON 编解码
  fs.writeFileSync(path.join(SHOT_DIR, 'browser-log.json'), JSON.stringify(logs, null, 2), 'utf8')
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
  // 处理控制台输出
  console.log('DONE', path.join(SHOT_DIR, 'browser-log.json'))
}
