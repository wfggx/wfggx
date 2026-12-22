/** 捕获知识大脑保存校核失败的完整违规清单（保存被拒，未写库） */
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
// 声明 reqBody：保存当前计算或界面状态
let reqBody = null, respBody = null
// 定义处理逻辑：HTTP 请求封装、图谱、页码、JSON 编解码、后端接口客户端，封装可复用行为
page.on('request', r => { if (/\/api\/v1\/graph\/edits$/.test(r.url()) && r.method() === 'POST') { try { reqBody = JSON.parse(r.postData()) } catch {} } })
// 定义处理逻辑：响应、HTTP 请求封装、图谱、页码、后端接口客户端，封装可复用行为
page.on('response', async r => { if (/\/api\/v1\/graph\/edits$/.test(r.url()) && r.request().method() === 'POST') { try { respBody = await r.json() } catch {} } })
// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click(); await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'))
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' }); await page.waitForSelector('.sit-svg'); await page.waitForTimeout(800)
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '编辑图谱' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.sit-cloud-item').first().click()
  // 声明 input：中文字段标签映射、页码、节点
  const input = page.locator('.node-edit-panel .field').filter({ has: page.locator('label', { hasText: '重命名' }) }).locator('input')
  // 调用后端接口：await input.fill('校核失败探测_请勿保存')，获取或写入真实数据
  await input.fill('校核失败探测_请勿保存')
  // 调用后端接口：名称、页码、节点，获取或写入真实数据
  await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 v：校核违规项
  const v = respBody?.data?.violations || []
  // 声明 byRule：规则通道
  const byRule = v.reduce((a, x) => (a[x.rule] = (a[x.rule] || 0) + 1, a), {})
  // 声明 byMsg：保存当前计算或界面状态
  const byMsg = v.reduce((a, x) => (a[x.message_zh] = (a[x.message_zh] || 0) + 1, a), {})
  // 处理控制台输出、总条数、编码、JSON 编解码
  console.log('RESP', JSON.stringify({ code: respBody?.code, message: respBody?.message, total: v.length, byRule,
    // 处理对象工具、排序
    topMessages: Object.entries(byMsg).sort((a, b) => b[1] - a[1]).slice(0, 12), sample: v.slice(0, 12) }))
  // 处理控制台输出、JSON 编解码
  console.log('REQ_SHAPE', JSON.stringify({ nodes: reqBody?.nodes?.length, edges: reqBody?.edges?.length,
    // 处理sampleNode: reqBody?.nodes?.[0], sampleEdge: reqBody?.edges?.[0]
    sampleNode: reqBody?.nodes?.[0], sampleEdge: reqBody?.edges?.[0],
    // 处理kinds: reqBody?.nodes?.reduce((a, n) => (a[n.kind] = (a[n.kind] 
    kinds: reqBody?.nodes?.reduce((a, n) => (a[n.kind] = (a[n.kind] || 0) + 1, a), {}) }))
  // 调用后端接口：校核验证、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'edit-03-validation-report.png'), fullPage: true })
  // 声明 close：标题、页码
  const close = page.locator('button[title="关闭"]')
  // 条件分支：if (await close.count()) await close.click()，按判定结果选择执行路径
  if (await close.count()) await close.click()
  // 处理控制台输出
  console.log('DONE')
// 处理控制台输出
} catch (e) { console.error('FAILED', e); process.exitCode = 1 } finally { await browser.close() }
