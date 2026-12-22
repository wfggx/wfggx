/** M34 真实数据走查：基础本体图谱、领域本体多维图谱、术语关系、基于领域本体的要素加工。 */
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
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('pageerror', e => errors.push(String(e)))
const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
fs.mkdirSync(outDir, { recursive: true })
const report = {}

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  if (await page.locator('.demo-account').count()) await page.locator('.demo-account').click()
  else {
    await page.locator('input').first().fill('admin')
    await page.locator('input[type=password]').fill('Admin@12345')
  }
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'))

  // 1. 菜单顺序（要素加工必须位于领域本体之后）
  const nav = await page.locator('.nav-item').allInnerTexts()
  report.navOrder = nav
  report.orderOk = nav.indexOf('领域本体') < nav.indexOf('要素加工')
    && nav.indexOf('本体管理') < nav.indexOf('要素加工')

  // 2. 本体管理 → 基础本体图谱
  await page.goto(`${BASE}/terms`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(600)
  report.foundation = {
    circles: await page.locator('.ontograph-svg circle').count(),
    kpis: await page.locator('.stat-card').allInnerTexts(),
    relRows: await page.locator('.data-table tbody tr').count(),
    desc: await page.locator('.page-desc').count(),
  }
  await page.screenshot({ path: path.join(outDir, 'm34-foundation-graph.png'), fullPage: true })

  // 3. 标准术语集 ↔ 术语库关系说明
  await page.getByRole('button', { name: /标准术语集/ }).click()
  await page.waitForTimeout(600)
  report.termRelation = {
    hasMainData: (await page.locator('body').innerText()).includes('主数据与运行投影'),
    rows: await page.locator('.data-table tbody tr').count(),
  }
  await page.screenshot({ path: path.join(outDir, 'm34-standard-terms.png'), fullPage: true })

  // 4. 领域本体 → 领域本体图谱 + 多维筛选
  await page.goto(`${BASE}/task-ontology`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.ontograph-svg', { timeout: 15000 })
  await page.waitForTimeout(400)
  report.domainGraph = {
    circles: await page.locator('.ontograph-svg circle').count(),
    kpis: await page.locator('.stat-card').allInnerTexts(),
  }
  await page.screenshot({ path: path.join(outDir, 'm34-domain-graph.png'), fullPage: true })
  // 选择「本体要素类型 = 规则」+「领域来源 = 内部标准术语集」
  const selects = page.locator('.card select.select')
  await selects.nth(0).selectOption('rule')
  await selects.nth(2).selectOption('internal_standard')
  await page.waitForFunction(() => {
    const k = [...document.querySelectorAll('.stat-card')].map(e => e.innerText).join(' ')
    return k.includes('当前命中\n30\n') || k.includes('当前命中\n138\n')
  }, null, { timeout: 15000 })
  await page.waitForSelector('.ontograph-svg', { timeout: 15000 })
  report.domainFiltered = {
    circles: await page.locator('.ontograph-svg circle').count(),
    kpis: await page.locator('.stat-card').allInnerTexts(),
    rows: await page.locator('.data-table tbody tr').count(),
  }
  await page.screenshot({ path: path.join(outDir, 'm34-domain-filtered.png'), fullPage: true })

  // 5. 要素加工 → 基于领域本体抽取
  await page.goto(`${BASE}/extraction`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(500)
  const exText = await page.locator('body').innerText()
  report.extraction = {
    hasBasis: exText.includes('抽取依据 · 领域本体范围'),
    hasToInstances: exText.includes('全部合规候选进知识实例'),
    hasGeneralBasedOnOntology: exText.includes('通用要素抽取（基于领域本体）'),
  }
  await page.screenshot({ path: path.join(outDir, 'm34-extraction.png'), fullPage: true })

  // 6. 全路由错误检查
  const routes = ['/', '/acceptance', '/documents', '/terms', '/task-ontology',
                  '/alignment', '/extraction', '/instances', '/impact', '/ops']
  report.routes = {}
  for (const r of routes) {
    await page.goto(`${BASE}${r}`, { waitUntil: 'networkidle' })
    await page.waitForTimeout(200)
    report.routes[r] = {
      desc: await page.locator('.page-desc, .sit-stage-desc').count(),
      textLen: (await page.locator('body').innerText()).length,
    }
  }
  report.errors = errors
  console.log(JSON.stringify(report, null, 2))
} finally {
  await browser.close()
}
