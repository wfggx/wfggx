/** 诊断重复候选按钮点击为何未触发请求。 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = 'http://127.0.0.1:5173'
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const browser = await chromium.launch({ headless: true, ...(fs.existsSync(CHROME) ? { executablePath: CHROME } : {}) })
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } })
page.on('request', r => console.log('REQ', r.method(), r.url()))
page.on('response', r => console.log('RES', r.status(), r.url()))
page.on('pageerror', e => console.log('PAGEERR', String(e)))
page.on('console', m => { if (m.type() === 'error') console.log('CONSOLE', m.text()) })
try {
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))
  await page.goto(`${BASE}/instances`, { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.data-table tbody tr')
  await page.getByRole('button', { name: /冲突与重复/ }).click()
  await page.waitForTimeout(600)
  const btn = page.locator('button').filter({ hasText: '重新扫描' }).first()
  console.log('SCAN_BTN', await btn.count(), await btn.isVisible(), await btn.evaluate(e => e.outerHTML))
  await btn.click()
  await page.waitForTimeout(1200)
  console.log('TOAST_AFTER_CLICK', await page.locator('.toast').last().textContent().catch(() => ''))
  await page.locator('button').filter({ hasText: '忽略' }).first().evaluate(e => e.click())
  await page.waitForTimeout(1200)
  console.log('TOAST_AFTER_DECIDE', await page.locator('.toast').last().textContent().catch(() => ''))
} catch (e) { console.log('FATAL', e) } finally { await browser.close() }
