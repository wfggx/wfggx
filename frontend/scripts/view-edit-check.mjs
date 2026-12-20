/** 视图"死界面"改造验收：矩阵/序列/时序/状态机/ER 的图形元素可编辑、可拖动、可保存。 */
import { chromium } from 'playwright'
import fs from 'fs'

const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const BASE = 'http://127.0.0.1:5173'
const API = 'http://127.0.0.1:8765/api/v1'

async function resetAll() {
  try {
    const lr = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) })
    const tok = (await lr.json()).data.access_token
    for (const c of cases) {
      await fetch(`${API}/views/${c.code}/edits/reset`, { method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${tok}` }, body: '{}' })
    }
  } catch (e) { console.log('resetAll warn:', String(e).slice(0, 100)) }
}
const OUT = '.e2e-shots/view-edit'
fs.mkdirSync(OUT, { recursive: true })
const results = []
function check(name, ok, detail = '') {
  results.push({ name, ok })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' — ' + detail : ''}`)
}

const cases = [
  { code: 'OV-6c', label: '序列图', editLabel: '编辑序列元素', probe: 'svg', dragNode: true },
  { code: 'CV-3', label: '时序图', editLabel: '编辑时序元素', probe: 'svg', dragNode: true },
  { code: 'SV-10b', label: '状态机', editLabel: '编辑状态节点', probe: 'svg', dragNode: true },
  { code: 'DIV-1', label: '实体关系', editLabel: '编辑实体节点', probe: 'svg', dragNode: true },
  { code: 'CV-5', label: '矩阵', editLabel: null, probe: 'table.matrix-cell-editable', dragNode: false },
]

await resetAll() // 干净基线
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1200 } })
  const jsErrors = []
  page.on('pageerror', e => jsErrors.push(String(e)))
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))

  for (const c of cases) {
    await page.goto(`${BASE}/views`, { waitUntil: 'domcontentloaded' })
    await page.locator('table.data-table tbody tr', { hasText: c.code }).first().click()
    await page.waitForTimeout(500)

    if (c.probe === 'table.matrix-cell-editable') {
      // 矩阵：可编辑单元格存在，点击切换级别
      const cells = page.locator('td.matrix-cell-editable')
      const n = await cells.count()
      check(`${c.label} 单元格可编辑`, n > 0, `cells=${n}`)
      if (n > 0) {
        const cell = cells.first()
        const before = await cell.getAttribute('style')
        await cell.click()
        await page.waitForTimeout(200)
        const after = await cell.getAttribute('style')
        check(`${c.label} 点击切换级别`, before !== after)
        // 保存 / 恢复原始
        const saveBtn = page.getByRole('button', { name: /保存/ })
        if (await saveBtn.count()) { await saveBtn.first().click(); await page.waitForTimeout(500) }
        const resetBtn = page.getByRole('button', { name: /恢复原始/ })
        if (await resetBtn.count()) { await resetBtn.first().click(); await page.waitForTimeout(400) }
      }
      continue
    }

    // SVG 类：编辑按钮存在
    const editBtn = c.editLabel ? page.getByRole('button', { name: c.editLabel }) : null
    if (!editBtn || !(await editBtn.count())) {
      check(`${c.label} 编辑按钮存在`, false, `期望 ${c.editLabel}`)
      continue
    }
    check(`${c.label} 编辑按钮存在`, true)
    await editBtn.click()
    await page.waitForTimeout(300)
    check(`${c.label} 编辑面板打开`, await page.locator('.node-edit-panel').count() > 0)

    // 拖动第一个带 data-node-id 且含 circle/rect 的可拖动元素（跳过纯文本消息节点）
    if (c.dragNode) {
      const nodes = page.locator('[data-node-id]')
      let node = null
      for (let i = 0; i < await nodes.count(); i++) {
        const cand = nodes.nth(i)
        if (await cand.evaluate(el => el.matches('circle,rect') || !!el.querySelector('circle,rect'))) { node = cand; break }
      }
      if (!node) { check(`${c.label} 存在可拖动图形元素`, false); continue }
      const readPos = () => node.evaluate(el => {
        const s = el.matches('circle,rect') ? el : el.querySelector('circle,rect')
        return s ? (s.getAttribute('cx') ?? s.getAttribute('x') ?? '') : ''
      })
      const before = await readPos()
      await node.scrollIntoViewIfNeeded()
      const isShape = await node.evaluate(el => el.matches('circle,rect'))
      const shape = isShape ? node : node.locator('circle,rect').first()
      const box = await shape.boundingBox()
      if (box) {
        const sx = box.x + box.width / 2, sy = box.y + box.height / 2
        await page.mouse.move(sx, sy)
        await page.mouse.down()
        await page.mouse.move(sx + 50, sy + 30, { steps: 8 })
        await page.mouse.up()
        await page.waitForTimeout(300)
      }
      const after = await readPos()
      check(`${c.label} 图形元素可拖动`, before !== after, `${before} -> ${after}`)
    }

    // 保存后重置清理
    const saveBtn = page.getByRole('button', { name: /保存/ })
    if (await saveBtn.count()) { await saveBtn.first().click(); await page.waitForTimeout(500) }
    const resetBtn = page.getByRole('button', { name: /恢复原始/ })
    if (await resetBtn.count()) { await resetBtn.first().click(); await page.waitForTimeout(400) }
    await page.screenshot({ path: `${OUT}/${c.code}.png`, fullPage: false })
  }

  check('无 JS 错误', jsErrors.length === 0, jsErrors.slice(0, 2).join(' | '))
  const failed = results.filter(r => !r.ok)
  console.log(`=== CHECKS ${results.length - failed.length}/${results.length} ===`)
  if (failed.length) process.exit(1)
} finally {
  await browser.close()
  await resetAll() // 清理测试数据
}
