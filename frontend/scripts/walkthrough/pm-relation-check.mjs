/** 文档关系写入/回显验证：新建一条临时关系，UI 确认后删除，恢复原状。 */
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
// 声明 API：后端接口客户端
const API = 'http://127.0.0.1:8765/api/v1'
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 SHOTS：保存当前计算或界面状态
const SHOTS = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-process')
// 声明 OUT：关系
const OUT = path.join(SCRIPT_DIR, 'pm-relation-results.json')

// 声明 login：保存当前计算或界面状态
const login = await fetch(`${API}/auth/login`, {
  // 处理请求头
  method: 'POST', headers: { 'Content-Type': 'application/json' },
  // 处理请求体、JSON 编解码
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }),
// 调用后端接口：}).then(r => r.json())，获取或写入真实数据
}).then(r => r.json())
// 声明 令牌：令牌
const token = login.data.access_token
// 声明 H：令牌
const H = { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }

// 声明 relationId：保存当前计算或界面状态
let relationId = null
// 声明 结果：结果
const result = {}
// 异常保护：try {，避免界面崩溃
try {
  // 声明 add：保存当前计算或界面状态
  const add = await fetch(`${API}/documents/1/relations`, {
    // 处理请求头
    method: 'POST', headers: H,
    // 处理请求体、JSON 编解码
    body: JSON.stringify({ targetId: 3, relationType: 'reference', note: '走查临时关系' }),
  })
  // 处理结果、状态
  result.addStatus = add.status
  // 处理结果
  result.addResponse = await add.json()
  // 处理结果
  relationId = result.addResponse?.data?.id ?? null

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
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('table.data-table tbody tr').filter({ hasText: 'ADRP 1-03' }).first().locator('a').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 detail：页码
  const detail = page.locator('.card').last()
  // 调用后端接口：名称，获取或写入真实数据
  await detail.getByRole('button', { name: /文档关系/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理结果
  result.uiRows = await detail.locator('tbody tr').count()
  // 处理结果
  result.uiText = (await detail.locator('tbody').textContent())?.replace(/\s+/g, ' ').trim().slice(0, 300)
  // 调用后端接口：关系、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(SHOTS, '13-documents-relation-created.png'), fullPage: true })
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
// 处理} catch (e) {
} catch (e) {
  // 处理结果、字符串工具
  result.error = String(e)
// 处理} finally {
} finally {
  // 条件分支：if (relationId !== null) {，按判定结果选择执行路径
  if (relationId !== null) {
    // 声明 del：保存当前计算或界面状态
    const del = await fetch(`${API}/documents/1/relations/${relationId}`, {
      // 处理请求头
      method: 'DELETE', headers: H,
    })
    // 处理结果、状态
    result.deleteStatus = del.status
    // 处理结果
    result.deleteResponse = await del.json()
  }
  // 处理结果、JSON 编解码
  fs.writeFileSync(OUT, JSON.stringify(result, null, 2), 'utf-8')
  // 处理控制台输出、结果、JSON 编解码
  console.log(JSON.stringify(result, null, 2))
}
