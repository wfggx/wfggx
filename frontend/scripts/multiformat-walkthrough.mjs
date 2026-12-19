// 多格式解析界面演练：验证上传控件支持 PDF/Word/Excel，文档列表正确显示格式，段落真实可见。
import { chromium } from 'playwright'
import fs from 'node:fs'

const BASE = 'http://127.0.0.1:5173'
const SHOTS = '.e2e-shots/multiformat'
fs.mkdirSync(SHOTS, { recursive: true })

const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const errors = []
page.on('pageerror', e => errors.push(String(e)))

async function shot(name, desc) {
  await page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: true })
  console.log(`  [shot] ${name}: ${desc}`)
}
async function goto(path) {
  await page.goto(BASE + path, { waitUntil: 'networkidle' })
  await page.waitForTimeout(500)
}

console.log('== 登录 ==')
await goto('/login')
await page.locator('.demo-account').click()
await page.locator('button[type=submit]').click()
await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
console.log('  已登录')

console.log('== 文档管理 ==')
await goto('/documents')
await page.waitForTimeout(800)

// 上传控件 accept 与提示
const accept = await page.locator('input[type=file]').getAttribute('accept')
const hint = await page.locator('text=支持 .txt / .pdf / .docx / .xlsx').count()
console.log('  accept =', accept, '| 多格式提示 =', hint > 0)
await shot('01-upload-controls', `上传控件 accept=${accept}`)

// 文档列表里的多格式文档
const bodyText = await page.locator('body').innerText()
const hasDocx = bodyText.includes('[多格式验证] Word样例')
const hasXlsx = bodyText.includes('[多格式验证] Excel样例')
console.log('  列表含 Word 文档 =', hasDocx, '| 含 Excel 文档 =', hasXlsx)
await shot('02-doc-list', '文档列表含 Word/Excel 样例')

// 打开 Word 文档看段落
if (hasDocx) {
  await page.locator('a', { hasText: '[多格式验证] Word样例' }).first().click()
  await page.waitForTimeout(600)
  const paragraphs = await page.locator('body').innerText()
  const hasTable = paragraphs.includes('Function | Description')
  const hasHeading = paragraphs.includes('War fighting Functions')
  console.log('  Word 段落含表格行 =', hasTable, '| 含标题 =', hasHeading)
  await shot('03-word-paragraphs', 'Word 文档解析段落（含表格）')
}

// 打开 Excel 文档看段落
await goto('/documents')
await page.waitForTimeout(600)
if (hasXlsx) {
  await page.locator('a', { hasText: '[多格式验证] Excel样例' }).first().click()
  await page.waitForTimeout(600)
  const paragraphs = await page.locator('body').innerText()
  const hasSheet1 = paragraphs.includes('工作表：术语表')
  const hasSheet2 = paragraphs.includes('ART 1.1.1')
  console.log('  Excel 段落含工作表1 =', hasSheet1, '| 含工作表2任务 =', hasSheet2)
  await shot('04-excel-paragraphs', 'Excel 文档解析段落（双工作表）')
}

const report = { accept, hasDocx, hasXlsx, jsErrors: errors, generatedAt: new Date().toISOString() }
fs.writeFileSync(`${SHOTS}/report.json`, JSON.stringify(report, null, 2))
console.log('== JS 错误 ==', errors.length)
await browser.close()
