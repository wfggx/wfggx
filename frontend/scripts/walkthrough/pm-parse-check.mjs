/** 文档解析按钮验证：下游数据已存在时后端应跳过重解析，UI 应展示真实结果。 */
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
// 声明 SHOTS：保存当前计算或界面状态
const SHOTS = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-process')
// 声明 OUT：保存当前计算或界面状态
const OUT = path.join(SCRIPT_DIR, 'pm-parse-results.json')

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
// 声明 parseResponses：保存当前计算或界面状态
const parseResponses = []
// 定义处理逻辑：响应、页码，封装可复用行为
page.on('response', async r => {
  // 条件分支：if (r.url().includes('/structure/parse')) {，按判定结果选择执行路径
  if (r.url().includes('/structure/parse')) {
    try { parseResponses.push({ status: r.status(), body: await r.json() }) } catch { /* ignore */ }
  }
})
// 声明 结果：结果
const result = {}
// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'))
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/documents`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('table.data-table tbody tr')
  // 声明 row：页码
  const row = page.locator('table.data-table tbody tr').filter({ hasText: 'ADRP 1-03' }).first()
  // 调用后端接口：名称，获取或写入真实数据
  await row.getByRole('button', { name: /解析/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1200)
  // 处理结果、轻提示、页码
  result.toast = (await page.locator('.toast').textContent())?.trim() || ''
  // 处理结果
  result.responses = parseResponses
  // 调用后端接口：轻提示、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(SHOTS, '14-documents-parse-toast.png'), fullPage: true })
// 处理} catch (e) {
} catch (e) {
  // 处理结果、字符串工具
  result.error = String(e)
// 处理} finally {
} finally {
  // 处理结果、JSON 编解码
  fs.writeFileSync(OUT, JSON.stringify(result, null, 2), 'utf-8')
  // 处理控制台输出、结果、JSON 编解码
  console.log(JSON.stringify(result, null, 2))
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
