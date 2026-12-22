/** 影响分析 / 上线验收 页面真实数据走查 */
import { chromium } from 'playwright'
// 模块依赖：节点，供本文件使用
import fs from 'node:fs'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve('../.e2e-shots/walkthrough-application')
// 处理fs.mkdirSync(OUT, { recursive: true })
fs.mkdirSync(OUT, { recursive: true })
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
// 声明 页码：页码
const page = await browser.newPage({ viewport: { width: 1680, height: 1050 } })
// 声明 errors：保存当前计算或界面状态
const errors = [], bad = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))
// 定义处理逻辑：响应、状态、页码，封装可复用行为
page.on('response', r => { if (r.status() >= 400) bad.push(`${r.status()} ${r.url().replace(BASE, '')}`) })
// 声明 log：控制台输出、JSON 编解码
const log = (k, v) => console.log(k, JSON.stringify(v))
// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click(); await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // ===== 影响分析 =====
  const t0 = Date.now()
  // 调用后端接口：影响分析、页码，获取或写入真实数据
  await page.goto(`${BASE}/impact`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 selects：页码
  const selects = page.locator('.card select')
  // 处理日期时间
  log('IMPACT_INIT', { ms: Date.now() - t0, selects: await selects.count(),
    // 处理firstOptions: await selects.nth(1).locator('option').count(),
    firstOptions: await selects.nth(1).locator('option').count(),
    // 处理页码、请求体
    text: (await page.locator('body').innerText()).slice(0, 700) })
  // 调用后端接口：影响分析、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'impact-01-initial.png'), fullPage: true })

  // 调用后端接口：await selects.nth(1).selectOption({ index: 1 })，获取或写入真实数据
  await selects.nth(1).selectOption({ index: 1 })
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '分析影响' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 处理页码
  log('IMPACT_RESULT', { kpis: await page.locator('.grid-kpi').innerText().catch(() => ''),
    // 处理页码
    badges: await page.locator('.badge-info').count(),
    // 处理页码
    rows: await page.locator('table.data-table tbody tr').count(),
    // 处理页码
    errorBox: await page.locator('.error-box').count(),
    // 处理页码、请求体
    text: (await page.locator('body').innerText()).slice(0, 1100) })
  // 调用后端接口：结果、影响分析、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'impact-02-result.png'), fullPage: true })

  // 错误提示：目标类型 node + 不存在编号
  await selects.nth(0).selectOption('node')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.card input[type=number]').fill('99999999')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '分析影响' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 处理页码
  log('IMPACT_ERROR', { errorBox: await page.locator('.error-box').count(),
    // 处理页码
    text: await page.locator('.error-box').innerText().catch(() => '') })

  // 知识包交付
  await page.getByRole('button', { name: '知识包交付' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 处理页码、请求体
  log('SUBSET_PANEL', { text: (await page.locator('body').innerText()).slice(0, 1100),
    // 处理页码
    rows: await page.locator('table.data-table tbody tr').count(),
    // 处理页码
    empty: await page.locator('.empty-box, .empty-hint').allTextContents() })
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '预览范围' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 处理页码、请求体
  log('SUBSET_PREVIEW_UI', { text: (await page.locator('body').innerText()).slice(-900) })
  // 调用后端接口：影响分析、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'impact-03-subsets.png'), fullPage: true })

  // ===== 上线验收 =====
  const t1 = Date.now()
  // 调用后端接口：上线验收、页码，获取或写入真实数据
  await page.goto(`${BASE}/acceptance`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 处理日期时间
  log('ACCEPTANCE', { ms: Date.now() - t1,
    // 处理页码、请求体
    text: (await page.locator('body').innerText()).slice(0, 1600),
    // 处理页码
    cards: await page.locator('.card').count(), rows: await page.locator('.spread').count() })
  // 调用后端接口：上线验收、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'acceptance-01-report.png'), fullPage: true })

  // 处理log('ERRORS', errors.slice(0, 20)); log('BAD_RESPONSES', bad.sli
  log('ERRORS', errors.slice(0, 20)); log('BAD_RESPONSES', bad.slice(0, 20))
  // 处理控制台输出
  console.log('DONE')
// 处理控制台输出
} catch (e) { console.error('FAILED', e); log('ERRORS', errors.slice(0, 20)); process.exitCode = 1 }
// 处理finally { await browser.close() }
finally { await browser.close() }
