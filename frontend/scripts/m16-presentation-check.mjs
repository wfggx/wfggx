import { chromium } from 'playwright'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const BASE = 'http://127.0.0.1:5173'

const results = []
function check(name, ok, detail = '') {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' :: ' + detail : ''}`)
}

const browser = await chromium.launch({ headless: true, executablePath: CHROME })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
page.on('pageerror', e => console.log('PAGEERR', String(e)))
try {
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // 逐视图验证标准形式渲染
  const cases = [
    { code: 'OV-3', label: '矩阵', probe: 'table.data-table', text: '强支撑' },
    { code: 'OV-6c', label: '序列图', probe: 'svg', text: 'T+0min' },
    { code: 'OV-4', label: '组织结构图', probe: 'svg', text: '' },
    { code: 'SV-8', label: '时序图', probe: 'svg', text: 'T+2' },
    { code: 'SV-1', label: '关联关系图', probe: 'svg', text: '指挥节点' },
    { code: 'OV-5a', label: '分解树', probe: 'svg', text: '' },
    { code: 'OV-6b', label: '状态机图', probe: 'svg', text: '待命' },
    { code: 'DIV-1', label: '实体关系图', probe: 'svg', text: '作战部队' },
    { code: 'SV-4', label: '活动流图', probe: 'svg', text: '占领集结地域' },
    { code: 'AV-2', label: '表格', probe: 'table.data-table', text: '集成字典' },
    { code: 'CV-7', label: '缺口矩阵', probe: 'table.data-table', text: '强支撑' },
    { code: 'SvcV-3b', label: '缺口矩阵', probe: 'table.data-table', text: '强支撑' },
  ]
  for (const c of cases) {
    await page.goto(`${BASE}/views`, { waitUntil: 'domcontentloaded' })
    await page.waitForSelector('table.data-table tbody tr', { timeout: 15000 })
    await page.locator('tr', { hasText: c.code }).first().click()
    await page.waitForTimeout(500)
    const badge = await page.locator('.badge').filter({ hasText: '标准形式' }).first().innerText().catch(() => '')
    const bodyText = await page.locator('body').innerText()
    const hasProbe = await page.locator(c.probe).count() > 0
    const hasText = bodyText.includes(c.text)
    check(`${c.code} ${c.label} 渲染`, hasProbe && hasText, `badge=${badge} probe=${hasProbe} text=${hasText}`)
  }

  // 形式标签分布：53 视图列表里应能看到多种形式
  const formLabels = new Set()
  const rows = await page.locator('table.data-table tbody tr').count()
  for (let i = 0; i < rows; i++) {
    const tds = await page.locator('table.data-table tbody tr').nth(i).locator('td')
    if (await tds.count() >= 3) formLabels.add((await tds.nth(2).innerText()).trim())
  }
  check('视图列表展示标准形式', formLabels.size >= 8, `forms=${[...formLabels].join(',')}`)

  // 序列图流转
  await page.locator('tr', { hasText: 'OV-6c' }).first().click()
  await page.waitForTimeout(400)
  const playBtn = page.getByRole('button', { name: '播放流转' })
  if (await playBtn.count()) {
    await playBtn.click()
    await page.waitForTimeout(1300)
    const step = await page.locator('.badge').filter({ hasText: '步骤' }).first().innerText()
    check('序列图流转播放', /步骤\s*[1-9]/.test(step), step)
  } else {
    check('序列图流转按钮存在', false, '未找到播放按钮')
  }

  console.log(`=== CHECKS ${results.filter(r => r.ok).length}/${results.length} ===`)
} finally {
  await browser.close()
}
const failed = results.filter(r => !r.ok)
if (failed.length) process.exit(1)
