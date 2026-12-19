/**
 * 补充演练：视图详情（OV-6c 序列图 / SV-1 组织图）、术语定向抽取深挖。
 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
const OUT = path.resolve(SCRIPT_DIR, '..', '.e2e-shots', 'real-run')
fs.mkdirSync(OUT, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
const page = await ctx.newPage()
const log = (...a) => console.log(...a)
const supp = { steps: [] }
let n = 30
async function shot(name, note) {
  n += 1
  const file = `${n}-${name}.png`
  await page.screenshot({ path: path.join(OUT, file), fullPage: true })
  supp.steps.push({ name, file, note })
  log(`  [shot] ${name} — ${note}`)
}
async function goto(route) {
  await page.goto(`${BASE}${route}`, { waitUntil: 'networkidle', timeout: 30000 })
  await page.waitForTimeout(400)
}
try {
  await goto('/login')
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })

  // 视图详情：OV-6c 序列图（OV 视角下）
  log('=== 视图详情 ===')
  await goto('/views')
  await page.getByRole('button', { name: /OV · 作战视角/ }).click()
  await page.waitForTimeout(400)
  await page.locator('.data-table tbody tr', { hasText: 'OV-6c' }).click()
  await page.waitForTimeout(900)
  const ov6c = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    return { hasSeq: t.includes('序列') || t.includes('事件追踪'), hasPlay: t.includes('播放') || t.includes('下一步'), svg: document.querySelectorAll('svg').length, text: t.slice(t.indexOf('OV-6c'), t.indexOf('OV-6c') + 220) }
  })
  supp.ov6c = ov6c
  await shot('view-ov6c-detail', `OV-6c 事件追踪序列图，播放控件=${ov6c.hasPlay}`)
  // 播放流转
  const playBtn = page.getByRole('button', { name: /播放|下一步/ }).first()
  if (await playBtn.count()) { await playBtn.click(); await page.waitForTimeout(900); await shot('view-ov6c-play', 'OV-6c 流程流转播放') }

  // SV-1 组织关系图
  await goto('/views')
  await page.getByRole('button', { name: /SV · 系统视角/ }).click()
  await page.waitForTimeout(400)
  await page.locator('.data-table tbody tr').filter({ has: page.locator('td.code', { hasText: /^SV-1$/ }) }).first().click()
  await page.waitForTimeout(900)
  const sv1 = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    return { hasEdit: t.includes('编辑'), nodes: document.querySelectorAll('svg circle, svg rect').length, text: t.slice(t.indexOf('SV-1'), t.indexOf('SV-1') + 200) }
  })
  supp.sv1 = sv1
  await shot('view-sv1-detail', `SV-1 系统接口设计，节点数≈${sv1.nodes}`)

  // 术语定向抽取深挖：先选文档，再选具体术语，看候选
  log('=== 术语定向抽取深挖 ===')
  await goto('/extraction')
  await page.locator('select').first().evaluate((el) => {
    const opt = [...el.options].find(o => (o.textContent || '').includes('ADRP 1-03'))
    if (opt) el.value = opt.value
    el.dispatchEvent(new Event('change', { bubbles: true }))
  })
  await page.waitForTimeout(500)
  await page.getByRole('button', { name: /术语定向抽取/ }).click()
  await page.waitForTimeout(400)
  // 点选前 3 个术语按钮
  const termBtns = page.locator('.card .btn.btn-sm')
  const picked = []
  for (let i = 0; i < 3; i++) {
    const b = termBtns.nth(i)
    if (await b.count()) { picked.push((await b.innerText()).trim()); await b.click() }
  }
  await page.getByRole('button', { name: /^术语抽取$/ }).click()
  await page.waitForTimeout(2500)
  const ext = await page.evaluate(() => {
    const t = (document.body.innerText || '').replace(/\s+/g, ' ')
    const m = t.match(/术语抽取候选（(\d+)）/)
    const rows = [...document.querySelectorAll('.data-table tbody tr')].slice(0, 5).map(r => (r.innerText || '').replace(/\s+/g, ' ').slice(0, 110))
    return { count: m ? Number(m[1]) : null, rows }
  })
  supp.extraction = { picked, ...ext }
  await shot('extraction-deep', `勾选术语[${picked.join('、')}]后抽取，候选=${ext.count}`)
  log('')
  supp.ok = true
} catch (e) {
  supp.ok = false; supp.error = String(e); log('FATAL', e); process.exitCode = 1
} finally {
  fs.writeFileSync(path.join(OUT, 'supplement.json'), JSON.stringify(supp, null, 2))
  log('补充报告写入', path.join(OUT, 'supplement.json'))
  await browser.close()
}
