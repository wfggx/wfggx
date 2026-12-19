/**
 * M14 真实浏览器验收：中文主名称、候选确认入口、实例修订、视图三维筛选、图谱样式/跳数。
 * 运行：node scripts/m14-governance-check.mjs [baseUrl]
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

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // 1) 术语页：中文主名称 + 候选页签 + 本体冻结
  await page.goto(`${BASE}/terms`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.data-table tbody tr')
  const terms = await page.evaluate(() => {
    const t = document.body.innerText || ''
    return {
      header: t.includes('中文主名称') && t.includes('英文名（详情）'),
      candidateTab: t.includes('待确认候选'),
      firstTerm: (document.querySelector('.data-table tbody tr')?.innerText || '').replace(/\s+/g, ' ').slice(0, 60),
    }
  })
  await page.getByRole('button', { name: '领域本体节点' }).click()
  await page.waitForTimeout(500)
  const ontology = await page.evaluate(() => {
    const t = document.body.innerText || ''
    return { frozen: t.includes('已冻结'), header: t.includes('英文名') }
  })
  log('TERMS', JSON.stringify(terms), 'ONTOLOGY', JSON.stringify(ontology))

  // 2) 实例页：人工修订入口
  await page.goto(`${BASE}/instances`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.data-table tbody tr')
  await page.getByRole('button', { name: '修订' }).first().click()
  await page.getByRole('button', { name: '人工修订归属' }).click()
  await page.waitForTimeout(500)
  const instanceEdit = await page.evaluate(() => {
    const t = document.body.innerText || ''
    return {
      form: t.includes('人工修订') && t.includes('中文主名称') && t.includes('英文名（详情）'),
      dimensions: t.includes('领域（逗号分隔）') && t.includes('视图代号（逗号分隔）'),
    }
  })
  log('INSTANCE_EDIT', JSON.stringify(instanceEdit))

  // 3) 视图页：领域/类型/链路筛选
  await page.goto(`${BASE}/views`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.data-table tbody tr')
  const viewFilters = await page.evaluate(() => {
    const t = document.body.innerText || ''
    return {
      facets: t.includes('按领域 / 类型 / 链路选择展示数据'),
      selects: document.querySelectorAll('.form-row select').length >= 3,
    }
  })
  log('VIEW_FILTERS', JSON.stringify(viewFilters))

  // 4) 图谱：样式/跳数/链路 + 子图裁剪
  await page.goto(`${BASE}/graph`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.graph-wrap svg circle')
  const before = await page.evaluate(() => ({
    styleUI: (document.body.innerText || '').includes('展示样式与链路裁剪'),
    nodes: document.querySelectorAll('.graph-wrap svg circle').length,
  }))
  await page.locator('.graph-wrap svg circle').first().click()
  await page.waitForTimeout(400)
  const graphCard = page.locator('.card').filter({ hasText: '展示样式与链路裁剪' })
  await graphCard.locator('select').nth(0).selectOption('ring')
  await graphCard.locator('select').nth(1).selectOption('1')
  await page.getByText('任务层级', { exact: true }).click()
  await page.getByRole('button', { name: '按当前节点裁剪' }).click()
  await page.waitForTimeout(1000)
  const after = await page.evaluate(() => {
    const t = document.body.innerText || ''
    const m = t.match(/语义网（(\d+) 节点/)
    return { nodes: m ? Number(m[1]) : null, subgraphNotice: t.includes('已按 1 跳裁剪') }
  })
  log('GRAPH', JSON.stringify(before), JSON.stringify(after))


  const checks = {
    termsChineseColumns: terms.header,
    candidateWorkflowUI: terms.candidateTab,
    ontologyFrozen: ontology.frozen && ontology.header,
    instanceEditUI: instanceEdit.form && instanceEdit.dimensions,
    viewFacetUI: viewFilters.facets && viewFilters.selects,
    graphStyleUI: before.styleUI,
    graphSubgraphApplied: after.subgraphNotice && after.nodes != null,
    noJsErrors: errors.length === 0,
  }
  log('\n=== CHECKS ===')
  for (const [k, v] of Object.entries(checks)) log(`${v ? 'PASS' : 'FAIL'} ${k}`)
  if (errors.length) log('JS ERRORS:', errors.slice(0, 5).join(' | '))
  if (Object.values(checks).some(v => !v)) process.exitCode = 1
} catch (e) {
  log('FATAL', e)
  process.exitCode = 1
} finally {
  await browser.close()
}
