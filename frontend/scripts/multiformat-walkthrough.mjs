// 多格式解析界面演练：验证上传控件支持 PDF/Word/Excel，文档列表正确显示格式，段落真实可见。
import { chromium } from 'playwright'
// 模块依赖：节点，供本文件使用
import fs from 'node:fs'

// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'
// 声明 SHOTS：保存当前计算或界面状态
const SHOTS = '.e2e-shots/multiformat'
// 处理fs.mkdirSync(SHOTS, { recursive: true })
fs.mkdirSync(SHOTS, { recursive: true })

// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 launchOpts：保存当前计算或界面状态
const launchOpts = { headless: true }
// 条件分支：if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROM，按判定结果选择执行路径
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch(launchOpts)
// 声明 页码：页码
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
// 声明 errors：保存当前计算或界面状态
const errors = []
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))

// 定义处理逻辑：函数要素、名称，封装可复用行为
async function shot(name, desc) {
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: true })
  // 处理控制台输出、名称
  console.log(`  [shot] ${name}: ${desc}`)
}
// 定义处理逻辑：函数要素，封装可复用行为
async function goto(path) {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(BASE + path, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
}

// 处理控制台输出
console.log('== 登录 ==')
// 调用后端接口：await goto('/login')，获取或写入真实数据
await goto('/login')
// 调用后端接口：页码，获取或写入真实数据
await page.locator('.demo-account').click()
// 调用后端接口：页码，获取或写入真实数据
await page.locator('button[type=submit]').click()
// 调用后端接口：页码，获取或写入真实数据
await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
// 处理控制台输出
console.log('  已登录')

// 处理控制台输出
console.log('== 文档管理 ==')
// 调用后端接口：await goto('/documents')，获取或写入真实数据
await goto('/documents')
// 调用后端接口：页码，获取或写入真实数据
await page.waitForTimeout(800)

// 上传控件 accept 与提示
const accept = await page.locator('input[type=file]').getAttribute('accept')
// 声明 hint：页码
const hint = await page.locator('text=支持 .txt / .pdf / .docx / .xlsx').count()
// 处理控制台输出
console.log('  accept =', accept, '| 多格式提示 =', hint > 0)
// 调用后端接口：await shot('01-upload-controls', `上传控件 accept=${accept}`)，获取或写入真实数据
await shot('01-upload-controls', `上传控件 accept=${accept}`)

// 文档列表里的多格式文档
const bodyText = await page.locator('body').innerText()
// 声明 hasDocx：保存当前计算或界面状态
const hasDocx = bodyText.includes('[多格式验证] Word样例')
// 声明 hasXlsx：保存当前计算或界面状态
const hasXlsx = bodyText.includes('[多格式验证] Excel样例')
// 处理控制台输出
console.log('  列表含 Word 文档 =', hasDocx, '| 含 Excel 文档 =', hasXlsx)
// 调用后端接口：await shot('02-doc-list', '文档列表含 Word/Excel 样例')，获取或写入真实数据
await shot('02-doc-list', '文档列表含 Word/Excel 样例')

// 打开 Word 文档看段落
if (hasDocx) {
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('a', { hasText: '[多格式验证] Word样例' }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 paragraphs：页码、请求体
  const paragraphs = await page.locator('body').innerText()
  // 声明 hasTable：保存当前计算或界面状态
  const hasTable = paragraphs.includes('Function | Description')
  // 声明 hasHeading：保存当前计算或界面状态
  const hasHeading = paragraphs.includes('War fighting Functions')
  // 处理控制台输出
  console.log('  Word 段落含表格行 =', hasTable, '| 含标题 =', hasHeading)
  // 调用后端接口：await shot('03-word-paragraphs', 'Word 文档解析段落（含表格）')，获取或写入真实数据
  await shot('03-word-paragraphs', 'Word 文档解析段落（含表格）')
}

// 打开 Excel 文档看段落
await goto('/documents')
// 调用后端接口：页码，获取或写入真实数据
await page.waitForTimeout(600)
// 条件分支：if (hasXlsx) {，按判定结果选择执行路径
if (hasXlsx) {
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('a', { hasText: '[多格式验证] Excel样例' }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 paragraphs：页码、请求体
  const paragraphs = await page.locator('body').innerText()
  // 声明 hasSheet1：保存当前计算或界面状态
  const hasSheet1 = paragraphs.includes('工作表：术语表')
  // 声明 hasSheet2：保存当前计算或界面状态
  const hasSheet2 = paragraphs.includes('ART 1.1.1')
  // 处理控制台输出
  console.log('  Excel 段落含工作表1 =', hasSheet1, '| 含工作表2任务 =', hasSheet2)
  // 调用后端接口：await shot('04-excel-paragraphs', 'Excel 文档解析段落（双工作表）')，获取或写入真实数据
  await shot('04-excel-paragraphs', 'Excel 文档解析段落（双工作表）')
}

// 声明 report：日期时间
const report = { accept, hasDocx, hasXlsx, jsErrors: errors, generatedAt: new Date().toISOString() }
// 处理JSON 编解码
fs.writeFileSync(`${SHOTS}/report.json`, JSON.stringify(report, null, 2))
// 处理控制台输出
console.log('== JS 错误 ==', errors.length)
// 调用后端接口：await browser.close()，获取或写入真实数据
await browser.close()
