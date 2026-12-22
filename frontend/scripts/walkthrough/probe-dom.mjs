// 模块依赖：import { chromium } from 'playwright'，供本文件使用
import { chromium } from 'playwright'
// 模块依赖：节点，供本文件使用
import fs from 'node:fs'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve('frontend/.e2e-shots/walkthrough-application')
// 处理fs.mkdirSync(OUT, { recursive: true })
fs.mkdirSync(OUT, { recursive: true })
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1680, height: 1050 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))
// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'))
  // 声明 t0：日期时间
  const t0 = Date.now()
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.sit-svg', { timeout: 20000 })
  // 处理控制台输出、日期时间
  console.log('LOAD_MS', Date.now() - t0)
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1200)
  // 处理控制台输出、JSON 编解码
  console.log('COUNTS', JSON.stringify({
    // 处理页码、节点
    nodes: await page.locator('.sit-node').count(),
    // 处理页码
    hits: await page.locator('.sit-hit').count(),
    // 处理页码
    edges: await page.locator('.sit-svg line, .sit-svg path').count(),
    // 处理页码
    modes: await page.locator('.sit-mode').allTextContents(),
    // 处理页码
    tools: await page.locator('.sit-tool').allTextContents(),
    // 处理领域来源集合、页码
    domainGroups: await page.locator('.sit-left .sit-domains').count(),
    // 处理领域来源集合、页码
    docButtons: await page.locator('.sit-left .sit-domains').nth(1).locator('button').allTextContents(),
    // 处理页码
    hud: await page.locator('.sit-hud-stats').innerText(),
  }))
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'probe-home.png'), fullPage: true })
  // 调用后端接口：页码、节点，获取或写入真实数据
  await page.locator('.sit-node').first().click({ force: true })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 处理控制台输出、JSON 编解码
  console.log('PROFILE', JSON.stringify({
    // 处理页码
    hasProfile: await page.locator('.sit-profile').count(),
    // 处理页码
    text: (await page.locator('.sit-right').innerText()).slice(0, 1200),
    // 处理页码
    selectedLabel: await page.locator('.sit-profile h3').allTextContents(),
    // 处理页码
    sourcePanel: await page.locator('.sit-source-wrap').count(),
  }))
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'probe-profile.png'), fullPage: true })
  // 处理控制台输出、JSON 编解码
  console.log('ERRORS', JSON.stringify(errors.slice(0, 20)))
// 处理} catch (e) {
} catch (e) {
  // 处理控制台输出
  console.error('FAILED', e)
  // 处理控制台输出、JSON 编解码
  console.log('ERRORS', JSON.stringify(errors.slice(0, 20)))
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally { await browser.close() }
} finally { await browser.close() }
