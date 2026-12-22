/**
 * 补充演练：视图详情（OV-6c 序列图 / SV-1 组织图）、术语定向抽取深挖。
 */
// 模块依赖：import { chromium } from 'playwright'，供本文件使用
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
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve(SCRIPT_DIR, '..', '.e2e-shots', 'real-run')
// 处理fs.mkdirSync(OUT, { recursive: true })
fs.mkdirSync(OUT, { recursive: true })
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 launchOpts：保存当前计算或界面状态
const launchOpts = { headless: true }
// 条件分支：if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROM，按判定结果选择执行路径
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch(launchOpts)
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 log：控制台输出
const log = (...a) => console.log(...a)
// 声明 supp：保存当前计算或界面状态
const supp = { steps: [] }
// 声明 n：保存当前计算或界面状态
let n = 30
// 定义处理逻辑：函数要素、名称，封装可复用行为
async function shot(name, note) {
  // 处理n += 1
  n += 1
  // 声明 file：名称
  const file = `${n}-${name}.png`
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, file), fullPage: true })
  // 处理名称
  supp.steps.push({ name, file, note })
  // 处理名称
  log(`  [shot] ${name} — ${note}`)
}
// 定义处理逻辑：函数要素，封装可复用行为
async function goto(route) {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle', timeout: 30000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
}
// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：await goto('/login')，获取或写入真实数据
  await goto('/login')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })

  // 视图详情：OV-6c 序列图（OV 视角下）
  log('=== 视图详情 ===')
  // 调用后端接口：await goto('/views')，获取或写入真实数据
  await goto('/views')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /OV · 作战视角/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.data-table tbody tr', { hasText: 'OV-6c' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 ov6c：页码
  const ov6c = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 返回浏览器文档对象，交付给调用方或渲染层
    return { hasSeq: t.includes('序列') || t.includes('事件追踪'), hasPlay: t.includes('播放') || t.includes('下一步'), svg: document.querySelectorAll('svg').length, text: t.slice(t.indexOf('OV-6c'), t.indexOf('OV-6c') + 220) }
  })
  // 处理supp.ov6c = ov6c
  supp.ov6c = ov6c
  // 调用后端接口：视图，获取或写入真实数据
  await shot('view-ov6c-detail', `OV-6c 事件追踪序列图，播放控件=${ov6c.hasPlay}`)
  // 播放流转
  const playBtn = page.getByRole('button', { name: /播放|下一步/ }).first()
  // 条件分支：页码、视图，按判定结果选择执行路径
  if (await playBtn.count()) { await playBtn.click(); await page.waitForTimeout(900); await shot('view-ov6c-play', 'OV-6c 流程流转播放') }

  // SV-1 组织关系图
  await goto('/views')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /SV · 系统视角/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 调用后端接口：编码、页码，获取或写入真实数据
  await page.locator('.data-table tbody tr').filter({ has: page.locator('td.code', { hasText: /^SV-1$/ }) }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 sv1：页码
  const sv1 = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 返回浏览器文档对象，交付给调用方或渲染层
    return { hasEdit: t.includes('编辑'), nodes: document.querySelectorAll('svg circle, svg rect').length, text: t.slice(t.indexOf('SV-1'), t.indexOf('SV-1') + 200) }
  })
  // 处理supp.sv1 = sv1
  supp.sv1 = sv1
  // 调用后端接口：视图，获取或写入真实数据
  await shot('view-sv1-detail', `SV-1 系统接口设计，节点数≈${sv1.nodes}`)

  // 术语定向抽取深挖：先选文档，再选具体术语，看候选
  log('=== 术语定向抽取深挖 ===')
  // 调用后端接口：要素抽取，获取或写入真实数据
  await goto('/extraction')
  // 定义处理逻辑：页码，封装可复用行为
  await page.locator('select').first().evaluate((el) => {
    // 声明 opt：保存当前计算或界面状态
    const opt = [...el.options].find(o => (o.textContent || '').includes('ADRP 1-03'))
    // 条件分支：if (opt) el.value = opt.value，按判定结果选择执行路径
    if (opt) el.value = opt.value
    // 处理el.dispatchEvent(new Event('change', { bubbles: true }))
    el.dispatchEvent(new Event('change', { bubbles: true }))
  })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /术语定向抽取/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 点选前 3 个术语按钮
  const termBtns = page.locator('.card .btn.btn-sm')
  // 声明 picked：保存当前计算或界面状态
  const picked = []
  // 声明 i：保存当前计算或界面状态
  for (let i = 0; i < 3; i++) {
    // 声明 b：保存当前计算或界面状态
    const b = termBtns.nth(i)
    // 条件分支：if (await b.count()) { picked.push((await b.innerText()).tri，按判定结果选择执行路径
    if (await b.count()) { picked.push((await b.innerText()).trim()); await b.click() }
  }
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /^术语抽取$/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(2500)
  // 声明 ext：页码
  const ext = await page.evaluate(() => {
    // 声明 t：浏览器文档对象、请求体
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    // 声明 m：保存当前计算或界面状态
    const m = t.match(/术语抽取候选（(\d+)）/)
    // 声明 rows：浏览器文档对象
    const rows = [...document.querySelectorAll('.data-table tbody tr')].slice(0, 5).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 110))
    // 返回数值工具，交付给调用方或渲染层
    return { count: m ? Number(m[1]) : null, rows }
  })
  // 处理要素抽取
  supp.extraction = { picked, ...ext }
  // 调用后端接口：要素抽取，获取或写入真实数据
  await shot('extraction-deep', `勾选术语[${picked.join('、')}]后抽取，候选=${ext.count}`)
  // 处理log('')
  log('')
  // 处理supp.ok = true
  supp.ok = true
// 处理} catch (e) {
} catch (e) {
  // 处理字符串工具
  supp.ok = false; supp.error = String(e); log('FATAL', e); process.exitCode = 1
// 处理} finally {
} finally {
  // 处理JSON 编解码
  fs.writeFileSync(path.join(OUT, 'supplement.json'), JSON.stringify(supp, null, 2))
  // 处理log('补充报告写入', path.join(OUT, 'supplement.json'))
  log('补充报告写入', path.join(OUT, 'supplement.json'))
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
