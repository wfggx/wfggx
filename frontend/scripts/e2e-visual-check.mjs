/**
 * 真实浏览器验收：登录 → 逐页截图 → 捕获 console 错误 / 页面异常 / 关键元素。
 * 运行：node scripts/e2e-visual-check.mjs [baseUrl]
 * 截图输出：frontend/.e2e-shots/ （.gitignore 排除）
 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
const OUT = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
fs.mkdirSync(OUT, { recursive: true })

const PAGES = [
  ['dashboard', '/', '概览'],
  ['documents', '/documents', '文档管理'],
  ['terms', '/terms', '术语与本体'],
  ['task-ontology', '/task-ontology', '任务领域本体'],
  ['alignment', '/alignment', '术语对齐'],
  ['extraction', '/extraction', '要素抽取'],
  ['review', '/review', '复核队列'],
  ['instances', '/instances', '知识实例'],
  ['views', '/views', '视图矩阵'],
  ['graph', '/graph', '全要素语义网'],
  ['impact', '/impact', '影响分析'],
  ['subsets', '/subsets', '裁剪包'],
  ['acceptance', '/acceptance', '上线验收'],
  ['ops', '/ops', '运维中心'],
]

const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push(`[console] ${m.text().slice(0, 200)}`) })
page.on('pageerror', e => errors.push(`[pageerror] ${String(e).slice(0, 200)}`))

function log(...a) { console.log(...a) }

try {
  // 登录
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  log('LOGIN OK, url =', page.url())

  const report = []
  for (const [key, route, name] of PAGES) {
    const before = errors.length
    let status = 'OK', note = ''
    try {
      await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle', timeout: 30000 })
      await page.waitForTimeout(800)
      // 统计渲染元素
      const info = await page.evaluate(() => ({
        tables: document.querySelectorAll('table').length,
        rows: document.querySelectorAll('tbody tr').length,
        cards: document.querySelectorAll('.card').length,
        errorBoxes: document.querySelectorAll('.error-box').length,
        spinners: document.querySelectorAll('.spinner').length,
        jsonPre: document.querySelectorAll('pre').length,
        buttons: document.querySelectorAll('button').length,
        bodyText: (document.body.innerText || '').slice(0, 30).replace(/\s+/g, ' '),
      }))
      note = `tables=${info.tables} rows=${info.rows} cards=${info.cards} errBox=${info.errorBoxes} spin=${info.spinners} pre=${info.jsonPre} btn=${info.buttons}`
      if (info.errorBoxes > 0) status = 'WARN(error-box)'
      await page.screenshot({ path: path.join(OUT, `${key}.png`), fullPage: true })
      report.push({ key, name, status, note, pageErrors: errors.length - before })
    } catch (e) {
      status = 'FAIL'
      note = String(e).slice(0, 150)
      report.push({ key, name, status, note, pageErrors: errors.length - before })
    }
  }

  log('\n=== 逐页渲染报告 ===')
  for (const r of report) {
    log(`${r.status.padEnd(18)} ${r.name.padEnd(12)} | ${r.note} | jsErr=${r.pageErrors}`)
  }
  log(`\n截图目录: ${OUT}`)
  log(`总 JS 错误: ${errors.length}`)
  if (errors.length) {
    log('--- 错误明细(前10) ---')
    errors.slice(0, 10).forEach(e => log('  ', e))
  }
} catch (e) {
  log('FATAL', e)
  process.exitCode = 1
} finally {
  await browser.close()
}
