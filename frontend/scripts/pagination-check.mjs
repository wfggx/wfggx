/**
 * 分页/搜索验收：文档、实例、术语三页真实浏览器交互。
 * 运行：node scripts/pagination-check.mjs [baseUrl]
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

const checks = {}
function log(...a) { console.log(...a) }

async function info() {
  return page.evaluate(() => ({
    rows: document.querySelectorAll('tbody tr').length,
    firstRow: (document.querySelector('tbody tr')?.innerText || '').replace(/\s+/g, ' ').slice(0, 80),
    pager: (document.querySelector('.pager')?.innerText || '').replace(/\s+/g, ' '),
    jsPre: document.querySelectorAll('pre').length,
  }))
}

async function checkPage(name, route, expectedLimit, searchPlaceholder, searchTerm) {
  await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(700)
  const before = await info()
  log(name, 'BEFORE', JSON.stringify(before))
  checks[`${name}_pageSize`] = before.rows > 0 && before.rows <= expectedLimit
  checks[`${name}_pager`] = before.pager.includes('共') && before.pager.includes('页')

  const next = page.getByRole('button', { name: '下一页' })
  if (await next.isEnabled()) {
    await next.click()
    await page.waitForTimeout(700)
    const after = await info()
    log(name, 'NEXT', JSON.stringify(after))
    checks[`${name}_nextPage`] = after.firstRow !== before.firstRow && after.rows <= expectedLimit
  } else {
    log(name, 'NEXT', 'disabled (single page)')
    checks[`${name}_nextPage`] = true
  }

  if (searchPlaceholder) {
    const input = page.getByPlaceholder(searchPlaceholder)
    await input.fill(searchTerm)
    await page.waitForTimeout(900)
    const filtered = await info()
    log(name, 'SEARCH', JSON.stringify(filtered))
    checks[`${name}_search`] = filtered.rows > 0 && filtered.rows <= expectedLimit
  }
}

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'))

  await checkPage('DOCUMENTS', '/documents', 10, '搜索标题/文号…', 'ADRP')
  await checkPage('INSTANCES', '/instances', 20, '搜索标签…', 'joint')
  await checkPage('TERMS', '/terms', 20, 'canonical 或别名', 'joint')

  checks.noJsErrors = errors.length === 0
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
