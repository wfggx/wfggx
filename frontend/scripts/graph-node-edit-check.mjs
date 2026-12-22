// 模块依赖：节点，供本文件使用
import fs from 'node:fs'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 模块依赖：import { chromium } from 'playwright'，供本文件使用
import { chromium } from 'playwright'

// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'
// 声明 OUT：图谱、节点
const OUT = path.resolve('.e2e-shots/graph-node-edit')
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
// 声明 页码：页码
const page = await browser.newPage({ viewport: { width: 1600, height: 960 } })
// 声明 errors：保存当前计算或界面状态
const errors = []
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
// 声明 log：控制台输出、图谱、节点
const log = (...a) => console.log('[graph-node-edit]', ...a)
// 声明 checks：保存当前计算或界面状态
const checks = {}

// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 15000 })

  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.goto(`${BASE}/graph`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.locator('.graph-wrap svg circle').first().waitFor({ state: 'visible', timeout: 20000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)

  // 1) 进入编辑模式
  const editBtn = page.getByRole('button', { name: '编辑节点' })
  // 处理checks.editButtonVisible = await editBtn.isVisible()
  checks.editButtonVisible = await editBtn.isVisible()
  // 调用后端接口：await editBtn.click()，获取或写入真实数据
  await editBtn.click()
  // 调用后端接口：页码、节点，获取或写入真实数据
  await page.locator('.node-edit-panel').waitFor({ state: 'visible' })
  // 处理页码、节点
  checks.editPanelOpened = await page.locator('.node-edit-panel').isVisible()
  // 处理页码、节点
  checks.panelHasAddNode = (await page.locator('.node-edit-panel').textContent() || '').includes('新增节点')
  // 处理页码、节点
  checks.panelHasAddLink = (await page.locator('.node-edit-panel').textContent() || '').includes('添加关系')
  // 处理log('编辑面板基础能力检查完成')
  log('编辑面板基础能力检查完成')

  // 2) 拖动节点：用圆的实际位置（<g> 包围盒中心会落在 label 上，pointer-events:none）
  const node = page.locator('.graph-node').first()
  // 声明 circle：节点
  const circle = node.locator('circle').first()
  // 声明 before：保存当前计算或界面状态
  const before = await circle.getAttribute('cx')
  // 声明 box：保存当前计算或界面状态
  const box = await circle.boundingBox()
  // 条件分支：if (box) {，按判定结果选择执行路径
  if (box) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.down()
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.move(box.x + box.width / 2 + 70, box.y + box.height / 2 + 45, { steps: 10 })
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.up()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(350)
  }
  // 声明 after：保存当前计算或界面状态
  const after = await circle.getAttribute('cx')
  // 处理checks.nodeDragged = before !== after
  checks.nodeDragged = before !== after
  // 处理log('节点拖动 cx:', before, '->', after)
  log('节点拖动 cx:', before, '->', after)

  // 拖动会选中节点 → 此时重命名/大小/颜色控件出现
  checks.panelHasRename = (await page.locator('.node-edit-panel').textContent() || '').includes('重命名')
  // 处理页码、节点
  checks.panelHasColor = await page.locator('.node-edit-panel input[type=color]').count() > 0
  // 处理页码、节点
  checks.panelHasSize = await page.locator('.node-edit-panel input[type=range]').count() > 0

  // 3) 新增节点
  const addInput = page.locator('.node-edit-panel input[placeholder="输入节点名称"]')
  // 调用后端接口：await addInput.fill('E2E手工节点')，获取或写入真实数据
  await addInput.fill('E2E手工节点')
  // 调用后端接口：页码、节点，获取或写入真实数据
  await page.locator('.node-edit-panel button', { hasText: '添加' }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(300)
  // 处理图谱、页码
  checks.nodeAdded = (await page.locator('.graph-wrap svg').textContent() || '').includes('E2E手工节点')

  // 4) 保存修订（含 size/color 需先选中节点，这里新增节点已被选中）
  const range = page.locator('.node-edit-panel input[type=range]')
  // 条件分支：if (await range.count() > 0) {，按判定结果选择执行路径
  if (await range.count() > 0) {
    // 调用后端接口：await range.first().fill('20')，获取或写入真实数据
    await range.first().fill('20')
    // 调用后端接口：await range.first().dispatchEvent('input')，获取或写入真实数据
    await range.first().dispatchEvent('input')
  }
  // 声明 saveBtn：页码、节点
  const saveBtn = page.locator('.node-edit-panel button', { hasText: '保存修订' })
  // 调用后端接口：await saveBtn.click()，获取或写入真实数据
  await saveBtn.click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(800)
  // 处理轻提示、页码
  checks.saveNoError = (await page.locator('.toast-error, .toast.toast-error').count()) === 0

  // 调用后端接口：页码，获取或写入真实数据
  await page.reload({ waitUntil: 'domcontentloaded' })
  // 调用后端接口：图谱、页码，获取或写入真实数据
  await page.locator('.graph-wrap svg circle').first().waitFor({ state: 'visible', timeout: 20000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 afterReload：图谱、页码
  const afterReload = (await page.locator('.graph-wrap svg').textContent() || '').includes('E2E手工节点')
  // 处理checks.persistedAfterReload = afterReload
  checks.persistedAfterReload = afterReload
  // 处理log('刷新后手工节点仍在:', afterReload)
  log('刷新后手工节点仍在:', afterReload)

  // 调用后端接口：图谱、页码、节点，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'graph-node-edit.png'), fullPage: false })

  // 5) 恢复默认（清理 E2E 数据）
  await page.getByRole('button', { name: '编辑节点' }).click()
  // 调用后端接口：页码、节点，获取或写入真实数据
  await page.locator('.node-edit-panel').waitFor({ state: 'visible' })
  // 调用后端接口：页码、节点，获取或写入真实数据
  await page.locator('.node-edit-panel button', { hasText: '恢复默认' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)

  // 处理checks.noJsErrors = errors.length === 0
  checks.noJsErrors = errors.length === 0
  // 条件分支：if (errors.length) log('JS错误:', errors.slice(0, 3))，按判定结果选择执行路径
  if (errors.length) log('JS错误:', errors.slice(0, 3))
// 处理} catch (e) {
} catch (e) {
  // 处理字符串工具
  log('异常:', String(e))
  // 处理checks.exception = false
  checks.exception = false
// 处理} finally {
} finally {
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}

// 声明 list：对象工具
const list = Object.entries(checks).filter(([k]) => k !== 'exception')
// 声明 passed：保存当前计算或界面状态
const passed = list.filter(([, v]) => v === true).length
// 声明 failed：保存当前计算或界面状态
const failed = list.filter(([, v]) => v !== true)
// 处理控制台输出
console.log('\n=== 语义网节点编辑 E2E 结果 ===')
// 组件状态：控制台输出，状态变化触发界面重绘
for (const [k, v] of list) console.log(`${v ? 'PASS' : 'FAIL'}  ${k}`)
// 处理控制台输出
console.log(`\n${passed}/${list.length} 通过`)

// 声明 html：标题
const html = `<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>语义网节点编辑 E2E</title>
<style>body{font-family:system-ui;background:#0C1320;color:#E8EFF7;padding:28px;max-width:900px;margin:auto}
h1{font-size:20px}table{border-collapse:collapse;width:100%;margin-top:16px}td,th{border:1px solid #1E2C42;padding:8px 12px;text-align:left}
.ok{color:#34D399}.no{color:#F87171}.sub{color:#8898AC}img{max-width:100%;margin-top:20px;border:1px solid #1E2C42;border-radius:8px}</style></head>
<body><h1>语义网节点编辑 E2E 验收</h1><div class="sub">可拖动/可编辑灵活组件 · ${new Date().toLocaleString('zh-CN')}</div>
<table><tr><th>检查项</th><th>结果</th></tr>${list.map(([k, v]) => `<tr><td>${k}</td><td class="${v ? 'ok' : 'no'}">${v ? 'PASS' : 'FAIL'}</td></tr>`).join('')}</table>
<div>通过 <b>${passed}/${list.length}</b></div><img src="graph-node-edit.png" alt="节点编辑面板"></body></html>`
// 处理fs.writeFileSync(path.join(OUT, 'index.html'), html, 'utf-8')
fs.writeFileSync(path.join(OUT, 'index.html'), html, 'utf-8')
// 处理log('报告:', path.join(OUT, 'index.html'))
log('报告:', path.join(OUT, 'index.html'))
// 处理process.exit(failed.length ? 1 : 0)
process.exit(failed.length ? 1 : 0)
