// 模块依赖：import { chromium } from 'playwright'，供本文件使用
import { chromium } from 'playwright'
// 模块依赖：节点，供本文件使用
import { fileURLToPath } from 'node:url'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '.e2e-shots', 'walkthrough-platform')
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
// 声明 页码：页码
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } })
// 调用后端接口：页码，获取或写入真实数据
await page.goto('http://127.0.0.1:5173/login', { waitUntil: 'networkidle' })
// 调用后端接口：页码，获取或写入真实数据
await page.locator('.demo-account').click()
// 调用后端接口：页码，获取或写入真实数据
await page.locator('button[type=submit]').click()
// 调用后端接口：页码，获取或写入真实数据
await page.waitForURL(url => !url.pathname.includes('/login'))
// 调用后端接口：页码、运行指标，获取或写入真实数据
await page.goto('http://127.0.0.1:5173/ops', { waitUntil: 'networkidle' })
// 调用后端接口：页码，获取或写入真实数据
await page.waitForTimeout(900)
// 遍历处理：for (const tabName of ['备份', '快照', '审计日志']) {，逐项生成或校验结果
for (const tabName of ['备份', '快照', '审计日志']) {
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.tab', { hasText: tabName }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 stateBox：页码
  const stateBox = await page.locator('.state-box').count()
  // 声明 stateText：页码
  const stateText = await page.locator('.state-box').textContent().catch(() => '')
  // 声明 rows：页码
  const rows = await page.locator('.data-table tbody tr').count()
  // 处理控制台输出、JSON 编解码
  console.log(JSON.stringify({ tab: tabName, stateBox, stateText: (stateText || '').trim(), rows }))
}
// 调用后端接口：await browser.close()，获取或写入真实数据
await browser.close()
