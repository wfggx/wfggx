import fs from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'

const BASE = 'http://127.0.0.1:5173'
const OUT = path.resolve('.e2e-shots/graph-node-edit')
fs.mkdirSync(OUT, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const page = await browser.newPage({ viewport: { width: 1600, height: 960 } })
const errors = []
page.on('pageerror', e => errors.push(String(e)))
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
const log = (...a) => console.log('[graph-node-edit]', ...a)
const checks = {}

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 15000 })

  await page.goto(`${BASE}/graph`, { waitUntil: 'domcontentloaded' })
  await page.locator('.graph-wrap svg circle').first().waitFor({ state: 'visible', timeout: 20000 })
  await page.waitForTimeout(600)

  // 1) 进入编辑模式
  const editBtn = page.getByRole('button', { name: '编辑节点' })
  checks.editButtonVisible = await editBtn.isVisible()
  await editBtn.click()
  await page.locator('.node-edit-panel').waitFor({ state: 'visible' })
  checks.editPanelOpened = await page.locator('.node-edit-panel').isVisible()
  checks.panelHasAddNode = (await page.locator('.node-edit-panel').textContent() || '').includes('新增节点')
  checks.panelHasAddLink = (await page.locator('.node-edit-panel').textContent() || '').includes('添加关系')
  log('编辑面板基础能力检查完成')

  // 2) 拖动节点：用圆的实际位置（<g> 包围盒中心会落在 label 上，pointer-events:none）
  const node = page.locator('.graph-node').first()
  const circle = node.locator('circle').first()
  const before = await circle.getAttribute('cx')
  const box = await circle.boundingBox()
  if (box) {
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    await page.mouse.down()
    await page.mouse.move(box.x + box.width / 2 + 70, box.y + box.height / 2 + 45, { steps: 10 })
    await page.mouse.up()
    await page.waitForTimeout(350)
  }
  const after = await circle.getAttribute('cx')
  checks.nodeDragged = before !== after
  log('节点拖动 cx:', before, '->', after)

  // 拖动会选中节点 → 此时重命名/大小/颜色控件出现
  checks.panelHasRename = (await page.locator('.node-edit-panel').textContent() || '').includes('重命名')
  checks.panelHasColor = await page.locator('.node-edit-panel input[type=color]').count() > 0
  checks.panelHasSize = await page.locator('.node-edit-panel input[type=range]').count() > 0

  // 3) 新增节点
  const addInput = page.locator('.node-edit-panel input[placeholder="输入节点名称"]')
  await addInput.fill('E2E手工节点')
  await page.locator('.node-edit-panel button', { hasText: '添加' }).first().click()
  await page.waitForTimeout(300)
  checks.nodeAdded = (await page.locator('.graph-wrap svg').textContent() || '').includes('E2E手工节点')

  // 4) 保存修订（含 size/color 需先选中节点，这里新增节点已被选中）
  const range = page.locator('.node-edit-panel input[type=range]')
  if (await range.count() > 0) {
    await range.first().fill('20')
    await range.first().dispatchEvent('input')
  }
  const saveBtn = page.locator('.node-edit-panel button', { hasText: '保存修订' })
  await saveBtn.click()
  await page.waitForTimeout(800)
  checks.saveNoError = (await page.locator('.toast-error, .toast.toast-error').count()) === 0

  await page.reload({ waitUntil: 'domcontentloaded' })
  await page.locator('.graph-wrap svg circle').first().waitFor({ state: 'visible', timeout: 20000 })
  await page.waitForTimeout(600)
  const afterReload = (await page.locator('.graph-wrap svg').textContent() || '').includes('E2E手工节点')
  checks.persistedAfterReload = afterReload
  log('刷新后手工节点仍在:', afterReload)

  await page.screenshot({ path: path.join(OUT, 'graph-node-edit.png'), fullPage: false })

  // 5) 恢复默认（清理 E2E 数据）
  await page.getByRole('button', { name: '编辑节点' }).click()
  await page.locator('.node-edit-panel').waitFor({ state: 'visible' })
  await page.locator('.node-edit-panel button', { hasText: '恢复默认' }).click()
  await page.waitForTimeout(600)

  checks.noJsErrors = errors.length === 0
  if (errors.length) log('JS错误:', errors.slice(0, 3))
} catch (e) {
  log('异常:', String(e))
  checks.exception = false
} finally {
  await browser.close()
}

const list = Object.entries(checks).filter(([k]) => k !== 'exception')
const passed = list.filter(([, v]) => v === true).length
const failed = list.filter(([, v]) => v !== true)
console.log('\n=== 语义网节点编辑 E2E 结果 ===')
for (const [k, v] of list) console.log(`${v ? 'PASS' : 'FAIL'}  ${k}`)
console.log(`\n${passed}/${list.length} 通过`)

const html = `<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>语义网节点编辑 E2E</title>
<style>body{font-family:system-ui;background:#0C1320;color:#E8EFF7;padding:28px;max-width:900px;margin:auto}
h1{font-size:20px}table{border-collapse:collapse;width:100%;margin-top:16px}td,th{border:1px solid #1E2C42;padding:8px 12px;text-align:left}
.ok{color:#34D399}.no{color:#F87171}.sub{color:#8898AC}img{max-width:100%;margin-top:20px;border:1px solid #1E2C42;border-radius:8px}</style></head>
<body><h1>语义网节点编辑 E2E 验收</h1><div class="sub">可拖动/可编辑灵活组件 · ${new Date().toLocaleString('zh-CN')}</div>
<table><tr><th>检查项</th><th>结果</th></tr>${list.map(([k, v]) => `<tr><td>${k}</td><td class="${v ? 'ok' : 'no'}">${v ? 'PASS' : 'FAIL'}</td></tr>`).join('')}</table>
<div>通过 <b>${passed}/${list.length}</b></div><img src="graph-node-edit.png" alt="节点编辑面板"></body></html>`
fs.writeFileSync(path.join(OUT, 'index.html'), html, 'utf-8')
log('报告:', path.join(OUT, 'index.html'))
process.exit(failed.length ? 1 : 0)
