/**
 * 知识治理线真实数据端到端走查（只读代码，不修改产品源码）。
 * 运行：node scripts/walkthrough/pm-governance-walkthrough.mjs [baseUrl]
 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
const SHOT_DIR = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-governance')
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
fs.mkdirSync(SHOT_DIR, { recursive: true })

const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
const page = await ctx.newPage()
const logs = { checks: [], consoleErrors: [], pageErrors: [], api: {}, ui: {} }
page.on('console', m => { if (m.type() === 'error') logs.consoleErrors.push(m.text()) })
page.on('pageerror', e => logs.pageErrors.push(String(e)))

const log = (name, payload) => {
  logs.checks.push({ name, payload, ts: new Date().toISOString() })
  console.log(name, JSON.stringify(payload))
}
const shot = async name => {
  const p = path.join(SHOT_DIR, name + '.png')
  await page.screenshot({ path: p, fullPage: true })
  return p
}
const api = (pathname, method = 'GET', body) => page.evaluate(async ({ pathname, method, body }) => {
  const token = sessionStorage.getItem('dkg.access')
  const res = await fetch('/api/v1' + pathname, {
    method,
    headers: { 'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  let env = null
  try { env = await res.json() } catch { /* ignore */ }
  return { status: res.status, code: env?.code, data: env?.data, message: env?.message }
}, { pathname, method, body })
const toastText = async () => {
  const t = page.locator('.toast').last()
  return await t.count() ? (await t.textContent() || '').trim() : ''
}
const domSnapshot = () => page.evaluate(() => {
  const text = document.body.innerText || ''
  const rows = document.querySelectorAll('.data-table tbody tr').length
  const pager = document.querySelector('.pager')?.innerText?.replace(/\s+/g, ' ').trim() || ''
  const srcRows = [...document.querySelectorAll('.src-row')].map(r => r.innerText.replace(/\s+/g, ' ').trim()).slice(0, 12)
  const srcDims = [...document.querySelectorAll('.src-group-title')].map(r => r.innerText.replace(/\s+/g, ' ').trim())
  const clipped = [...document.querySelectorAll('.data-table td,.stat-value,.card-title')]
    .filter(el => el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0)
    .slice(0, 10).map(el => ({ cls: el.className, text: el.innerText.slice(0, 50), sw: el.scrollWidth, cw: el.clientWidth }))
  return {
    rows, pager, srcDims, srcRows,
    hasNullLiteral: /\bnull\b/i.test(text),
    hasUndefined: /\bundefined\b/i.test(text),
    clipped,
    textSample: text.replace(/\s+/g, ' ').slice(0, 900),
  }
})

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))
  log('LOGIN', { url: page.url(), token: !!(await page.evaluate(() => sessionStorage.getItem('dkg.access'))) })

  // ========== 一、术语管理 /terms ==========
  await page.goto(`${BASE}/terms`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.data-table tbody tr')
  logs.api.termsBaseline = await api('/terms?page=1&limit=5')
  logs.api.candidatesBaseline = await api('/terms?workflowStatus=candidate&page=1&limit=10')
  log('TERMS_LIST', await domSnapshot())
  await shot('terms-list')

  // 搜索命中与空状态
  const searchInput = page.locator('input[placeholder="canonical 或别名"]')
  await searchInput.fill('走查测试术语')
  await page.waitForTimeout(500)
  log('TERMS_SEARCH_HIT', await domSnapshot())
  await shot('terms-search-hit')
  await searchInput.fill('不存在的术语zzz')
  await page.waitForTimeout(500)
  log('TERMS_SEARCH_EMPTY', await domSnapshot())
  await shot('terms-search-empty')
  await searchInput.fill('')
  await page.waitForTimeout(500)

  // 分页：切到 10 条/页后翻页
  const termsPager = page.locator('.pager').first()
  await termsPager.locator('select').selectOption('10')
  await page.waitForTimeout(400)
  const beforeNext = await domSnapshot()
  await termsPager.getByRole('button', { name: '下一页' }).click()
  await page.waitForTimeout(400)
  const afterNext = await domSnapshot()
  log('TERMS_PAGINATION', { before: beforeNext.pager, after: afterNext.pager, rowCounts: [beforeNext.rows, afterNext.rows] })
  await shot('terms-pagination-page2')

  // 术语来源面板
  await page.getByRole('button', { name: '来源', exact: true }).first().click()
  await page.waitForSelector('.src-panel')
  logs.api.termProvenance = await api('/provenance/terms/1')
  log('TERMS_SOURCE_PANEL', await domSnapshot())
  await shot('terms-source-panel')
  const closeSource = page.getByRole('button', { name: '关闭' })
  if (await closeSource.count()) await closeSource.last().click()

  // 候选修订 + 确认发布
  await page.getByRole('button', { name: /待确认候选/ }).click()
  await page.waitForTimeout(500)
  const candRow = page.locator('.data-table tbody tr').filter({ hasText: 'capability' }).first()
  log('TERMS_CANDIDATE_LIST', { rowCount: await candRow.count(), snapshot: await domSnapshot() })
  await shot('terms-candidate-list')
  if (await candRow.count()) {
    await candRow.getByRole('button', { name: /修订/ }).click()
    const editCard = page.locator('.card').filter({ hasText: '修订候选' }).last()
    const inputs = editCard.locator('input.input')
    await inputs.nth(0).fill('能力')
    await inputs.nth(1).fill('capability')
    await inputs.nth(2).fill('Activity')
    await inputs.nth(3).fill('候选术语人工修订后确认')
    await shot('terms-candidate-edit')
    await editCard.getByRole('button', { name: '保存修订' }).click()
    await page.waitForTimeout(600)
    log('TERMS_CANDIDATE_EDIT_SAVE', { toast: await toastText(), api: await api('/terms?workflowStatus=candidate&page=1&limit=10') })
    await shot('terms-candidate-after-edit')
    const editedRow = page.locator('.data-table tbody tr').filter({ hasText: '能力' }).first()
    await editedRow.getByRole('button', { name: /确认发布/ }).click()
    await page.waitForTimeout(700)
    log('TERMS_CANDIDATE_CONFIRM', { toast: await toastText(), api: await api('/terms?search=%E8%83%BD%E5%8A%9B&page=1&limit=10') })
    await shot('terms-candidate-confirmed')
  }

  // 未归属术语转本体
  await page.getByRole('button', { name: /术语库/ }).click()
  await page.waitForTimeout(300)
  await page.locator('input[placeholder="canonical 或别名"]').fill('走查测试术语')
  await page.waitForTimeout(500)
  const testRow = page.locator('.data-table tbody tr').filter({ hasText: '走查测试术语' }).first()
  log('TERMS_UNLINKED_ROW', { rowText: await testRow.innerText() })
  if (await testRow.getByRole('button', { name: /进本体/ }).count()) {
    await testRow.getByRole('button', { name: /进本体/ }).click()
    await page.waitForTimeout(700)
    log('TERMS_TO_ONTOLOGY', { toast: await toastText(), api: await api('/terms?search=%E8%B5%B0%E6%9F%A5%E6%B5%8B%E8%AF%95%E6%9C%AF%E8%AF%AD&page=1&limit=10') })
  } else {
    log('TERMS_TO_ONTOLOGY', { skipped: true, rowText: await testRow.innerText() })
  }
  await shot('terms-to-ontology')

  // 本体节点来源面板
  await page.locator('input[placeholder="canonical 或别名"]').fill('')
  await page.getByRole('button', { name: /领域本体节点/ }).click()
  await page.waitForSelector('.data-table tbody tr')
  await page.locator('.data-table tbody tr').first().click()
  await page.waitForSelector('.src-panel')
  logs.api.ontologyProvenance = await api('/provenance/ontology/1')
  log('ONTOLOGY_SOURCE_PANEL', await domSnapshot())
  await shot('ontology-source-panel')

  // ========== 二、领域本体 /task-ontology ==========
  await page.goto(`${BASE}/task-ontology`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.data-table tbody tr')
  logs.api.domainStats = await api('/domain-ontology/stats')
  logs.api.domainTasks = await api('/domain-ontology/tasks?page=1&limit=5')
  log('DOMAIN_ONTOLOGY_STATS', await domSnapshot())
  await shot('task-ontology-stats')

  const taskSearch = page.locator('input[placeholder="任务码或中英文名称"]')
  await taskSearch.fill('1.1.1')
  await page.waitForTimeout(600)
  log('DOMAIN_ONTOLOGY_SEARCH', await domSnapshot())
  await shot('task-ontology-search')
  await taskSearch.fill('')
  await page.waitForTimeout(600)
  await page.locator('select.select').filter({ has: page.locator('option', { hasText: 'L3' }) }).first().selectOption('3')
  await page.waitForTimeout(600)
  log('DOMAIN_ONTOLOGY_LEVEL_FILTER', await domSnapshot())
  await shot('task-ontology-level-filter')
  await page.locator('select.select').filter({ has: page.locator('option', { hasText: 'L3' }) }).first().selectOption('')
  await page.waitForTimeout(600)

  await page.locator('.data-table tbody tr').first().click()
  await page.waitForTimeout(600)
  log('DOMAIN_ONTOLOGY_DETAIL', await domSnapshot())
  await page.getByRole('button', { name: '核对覆盖' }).click()
  await page.waitForTimeout(600)
  log('DOMAIN_ONTOLOGY_CHECK', { toast: await toastText(), snapshot: await domSnapshot() })
  await shot('task-ontology-check')
  log('DOMAIN_ONTOLOGY_REBUILD_ENTRY', {
    rebuildButton: await page.getByRole('button', { name: /重建任务本体/ }).count(),
    clicked: false,
  })

  // ========== 三、知识实例 /instances ==========
  await page.goto(`${BASE}/instances`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.data-table tbody tr')
  logs.api.instancesBaseline = await api('/instances?page=1&limit=5')
  log('INSTANCES_LIST', await domSnapshot())
  await shot('instances-list')

  const instSearch = page.locator('input[placeholder="搜索标签…"]')
  await instSearch.fill('战术单位动员')
  await page.waitForTimeout(600)
  log('INSTANCES_SEARCH', await domSnapshot())
  await shot('instances-search')
  await instSearch.fill('')
  await page.waitForTimeout(600)

  const docSelect = page.locator('select.input').first()
  const docOptions = await docSelect.locator('option').allTextContents()
  await docSelect.selectOption({ index: 1 })
  await page.waitForTimeout(600)
  log('INSTANCES_DOC_FILTER', { docOptions: docOptions.slice(0, 8), snapshot: await domSnapshot() })
  await shot('instances-doc-filter')
  await docSelect.selectOption('')
  await page.waitForTimeout(600)

  // 打开带文档的实例 #51（搜索后第二行），检查证据与来源
  await instSearch.fill('第1.1条执行战术单位动员')
  await page.waitForTimeout(600)
  const instRows = page.locator('.data-table tbody tr')
  if (await instRows.count() >= 2) {
    await instRows.nth(1).locator('a').click()
  } else {
    await instRows.first().locator('a').click()
  }
  await page.waitForSelector('.src-panel')
  logs.api.instanceProvenance = await api('/provenance/instances/51')
  logs.api.instanceEvidence = await api('/instances/51/evidence')
  log('INSTANCES_DETAIL_EVIDENCE_SOURCE', await domSnapshot())
  await shot('instances-detail-evidence-source')

  // 实例人工修订（用 #1，记录前后并供后续 API/DB 校验）
  await instSearch.fill('')
  await page.waitForTimeout(600)
  logs.api.instanceBeforeEdit = await api('/instances/1')
  await page.locator('.data-table tbody tr').first().getByRole('button', { name: /修订/ }).click()
  await page.getByRole('button', { name: '人工修订归属' }).click()
  const editInputs = page.locator('.card').filter({ hasText: '人工修订' }).last().locator('input.input')
  const before = logs.api.instanceBeforeEdit.data
  await editInputs.nth(0).fill(before.label)
  await editInputs.nth(1).fill((before.labelEn || before.label) + ' [E2E]')
  await editInputs.nth(2).fill([...(before.domains || []), 'Activity'].join(','))
  await editInputs.nth(3).fill([...(before.tasks || []), '1.1.1'].join(','))
  await editInputs.nth(4).fill([...(before.views || []), 'AV-2'].join(','))
  await shot('instances-edit-form')
  await page.getByRole('button', { name: '保存修订' }).click()
  await page.waitForTimeout(700)
  logs.api.instanceAfterEdit = await api('/instances/1')
  log('INSTANCES_EDIT_SAVE', { toast: await toastText(), before, after: logs.api.instanceAfterEdit.data })
  await shot('instances-edit-saved')

  // 视图矩阵 / 语义网页签可点性
  await page.getByRole('button', { name: /视图矩阵/ }).click()
  await page.waitForTimeout(700)
  log('INSTANCES_MATRIX_TAB', await domSnapshot())
  await shot('instances-matrix-tab')
  await page.getByRole('button', { name: /语义网/ }).click()
  await page.waitForTimeout(700)
  log('INSTANCES_GRAPH_TAB', await domSnapshot())
  await shot('instances-graph-tab')

  // 重复候选：扫描 + 单项忽略决策（不合并）
  await page.getByRole('button', { name: /冲突与重复/ }).click()
  await page.waitForTimeout(600)
  logs.api.duplicatesBefore = await api('/instances/duplicates?page=1&limit=100')
  log('INSTANCES_DUPLICATES_BEFORE', await domSnapshot())
  await shot('instances-duplicates-before')
  await page.getByRole('button', { name: /重新扫描/ }).click()
  await page.waitForTimeout(900)
  logs.api.duplicatesAfterScan = await api('/instances/duplicates?page=1&limit=100')
  log('INSTANCES_DUPLICATES_SCAN', { toast: await toastText(), beforeTotal: logs.api.duplicatesBefore.data?.total, afterTotal: logs.api.duplicatesAfterScan.data?.total })
  await shot('instances-duplicates-after-scan')
  const dupRow = page.locator('.data-table tbody tr').filter({ has: page.getByRole('button', { name: '忽略' }) }).first()
  if (await dupRow.count()) {
    const dupText = (await dupRow.innerText()).replace(/\s+/g, ' ').slice(0, 220)
    await dupRow.getByRole('button', { name: '忽略' }).click()
    await page.waitForTimeout(600)
    logs.api.duplicateDecision = await api('/instances/duplicates?page=1&limit=100')
    log('INSTANCES_DUPLICATE_DECISION', { toast: await toastText(), rowText: dupText, after: logs.api.duplicateDecision.data?.items?.[0] })
  } else {
    log('INSTANCES_DUPLICATE_DECISION', { skipped: true })
  }
  await shot('instances-duplicates-after-decision')

  log('FINAL_ERRORS', { console: logs.consoleErrors.slice(0, 20), page: logs.pageErrors.slice(0, 20) })
} catch (e) {
  log('FATAL', { message: String(e), stack: String(e?.stack || '') })
  try { await shot('fatal') } catch { /* ignore */ }
  process.exitCode = 1
} finally {
  fs.writeFileSync(path.join(SHOT_DIR, 'browser-log.json'), JSON.stringify(logs, null, 2), 'utf8')
  await browser.close()
  console.log('DONE', path.join(SHOT_DIR, 'browser-log.json'))
}
