/** 诊断重复候选按钮点击为何未触发请求。 */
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
const BASE = 'http://127.0.0.1:5173'
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch({ headless: true, ...(fs.existsSync(CHROME) ? { executablePath: CHROME } : {}) })
// 声明 页码：页码
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } })
// 处理HTTP 请求封装、控制台输出、页码
page.on('request', r => console.log('REQ', r.method(), r.url()))
// 处理响应、控制台输出、状态、页码
page.on('response', r => console.log('RES', r.status(), r.url()))
// 处理控制台输出、字符串工具、页码
page.on('pageerror', e => console.log('PAGEERR', String(e)))
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') console.log('CONSOLE', m.text()) })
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
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/instances`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /冲突与重复/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 btn：页码
  const btn = page.locator('button').filter({ hasText: '重新扫描' }).first()
  // 处理控制台输出
  console.log('SCAN_BTN', await btn.count(), await btn.isVisible(), await btn.evaluate(e => e.outerHTML))
  // 调用后端接口：await btn.click()，获取或写入真实数据
  await btn.click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1200)
  // 处理控制台输出、轻提示、页码
  console.log('TOAST_AFTER_CLICK', await page.locator('.toast').last().textContent().catch(() => ''))
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button').filter({ hasText: '忽略' }).first().evaluate(e => e.click())
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1200)
  // 处理控制台输出、轻提示、页码
  console.log('TOAST_AFTER_DECIDE', await page.locator('.toast').last().textContent().catch(() => ''))
// 处理控制台输出
} catch (e) { console.log('FATAL', e) } finally { await browser.close() }
