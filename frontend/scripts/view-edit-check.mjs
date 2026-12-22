/** 视图"死界面"改造验收：矩阵/序列/时序/状态机/ER 的图形元素可编辑、可拖动、可保存。 */
import { chromium } from 'playwright'
// 模块依赖：import fs from 'fs'，供本文件使用
import fs from 'fs'

// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'
// 声明 API：后端接口客户端
const API = 'http://127.0.0.1:8765/api/v1'

// 定义处理逻辑：函数要素，封装可复用行为
async function resetAll() {
  // 异常保护：try {，避免界面崩溃
  try {
    // 声明 lr：请求头
    const lr = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      // 处理请求体、JSON 编解码
      body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) })
    // 声明 tok：保存当前计算或界面状态
    const tok = (await lr.json()).data.access_token
    // 遍历处理：for (const c of cases) {，逐项生成或校验结果
    for (const c of cases) {
      // 调用后端接口：编码，获取或写入真实数据
      await fetch(`${API}/views/${c.code}/edits/reset`, { method: 'POST',
        // 处理请求头、请求体
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${tok}` }, body: '{}' })
    }
  // 处理控制台输出、字符串工具
  } catch (e) { console.log('resetAll warn:', String(e).slice(0, 100)) }
}
// 声明 OUT：视图
const OUT = '.e2e-shots/view-edit'
// 处理fs.mkdirSync(OUT, { recursive: true })
fs.mkdirSync(OUT, { recursive: true })
// 声明 results：保存当前计算或界面状态
const results = []
// 定义处理逻辑：函数要素、名称，封装可复用行为
function check(name, ok, detail = '') {
  // 处理名称
  results.push({ name, ok })
  // 处理控制台输出、名称
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' — ' + detail : ''}`)
}

// 声明 cases：保存当前计算或界面状态
const cases = [
  // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
  { code: 'OV-6c', label: '序列图', editLabel: '编辑序列元素', probe: 'svg', dragNode: true },
  // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
  { code: 'CV-3', label: '时序图', editLabel: '编辑时序元素', probe: 'svg', dragNode: true },
  // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
  { code: 'SV-10b', label: '状态机', editLabel: '编辑状态节点', probe: 'svg', dragNode: true },
  // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
  { code: 'DIV-1', label: '实体关系', editLabel: '编辑实体节点', probe: 'svg', dragNode: true },
  // 表达式/配置：矩阵、中文字段标签映射、编码，绑定数据与事件
  { code: 'CV-5', label: '矩阵', editLabel: null, probe: 'table.matrix-cell-editable', dragNode: false },
]

await resetAll() // 干净基线
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
// 异常保护：try {，避免界面崩溃
try {
  // 声明 页码：页码
  const page = await browser.newPage({ viewport: { width: 1600, height: 1200 } })
  // 声明 jsErrors：保存当前计算或界面状态
  const jsErrors = []
  // 处理字符串工具、页码
  page.on('pageerror', e => jsErrors.push(String(e)))
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // 遍历处理：for (const c of cases) {，逐项生成或校验结果
  for (const c of cases) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.goto(`${BASE}/views`, { waitUntil: 'domcontentloaded' })
    // 调用后端接口：编码、页码，获取或写入真实数据
    await page.locator('table.data-table tbody tr', { hasText: c.code }).first().click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(500)

    // 条件分支：矩阵，按判定结果选择执行路径
    if (c.probe === 'table.matrix-cell-editable') {
      // 矩阵：可编辑单元格存在，点击切换级别
      const cells = page.locator('td.matrix-cell-editable')
      // 声明 n：保存当前计算或界面状态
      const n = await cells.count()
      // 处理中文字段标签映射
      check(`${c.label} 单元格可编辑`, n > 0, `cells=${n}`)
      // 条件分支：if (n > 0) {，按判定结果选择执行路径
      if (n > 0) {
        // 声明 cell：保存当前计算或界面状态
        const cell = cells.first()
        // 声明 before：保存当前计算或界面状态
        const before = await cell.getAttribute('style')
        // 调用后端接口：await cell.click()，获取或写入真实数据
        await cell.click()
        // 调用后端接口：页码，获取或写入真实数据
        await page.waitForTimeout(200)
        // 声明 after：保存当前计算或界面状态
        const after = await cell.getAttribute('style')
        // 处理中文字段标签映射
        check(`${c.label} 点击切换级别`, before !== after)
        // 保存 / 恢复原始
        const saveBtn = page.getByRole('button', { name: /保存/ })
        // 条件分支：页码，按判定结果选择执行路径
        if (await saveBtn.count()) { await saveBtn.first().click(); await page.waitForTimeout(500) }
        // 声明 resetBtn：名称、页码
        const resetBtn = page.getByRole('button', { name: /恢复原始/ })
        // 条件分支：页码，按判定结果选择执行路径
        if (await resetBtn.count()) { await resetBtn.first().click(); await page.waitForTimeout(400) }
      }
      // 处理continue
      continue
    }

    // SVG 类：编辑按钮存在
    const editBtn = c.editLabel ? page.getByRole('button', { name: c.editLabel }) : null
    // 条件分支：if (!editBtn || !(await editBtn.count())) {，按判定结果选择执行路径
    if (!editBtn || !(await editBtn.count())) {
      // 处理中文字段标签映射
      check(`${c.label} 编辑按钮存在`, false, `期望 ${c.editLabel}`)
      // 处理continue
      continue
    }
    // 处理中文字段标签映射
    check(`${c.label} 编辑按钮存在`, true)
    // 调用后端接口：await editBtn.click()，获取或写入真实数据
    await editBtn.click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(300)
    // 处理中文字段标签映射、页码、节点
    check(`${c.label} 编辑面板打开`, await page.locator('.node-edit-panel').count() > 0)

    // 拖动第一个带 data-node-id 且含 circle/rect 的可拖动元素（跳过纯文本消息节点）
    if (c.dragNode) {
      // 声明 nodes：页码、节点
      const nodes = page.locator('[data-node-id]')
      // 声明 节点：节点
      let node = null
      // 声明 i：保存当前计算或界面状态
      for (let i = 0; i < await nodes.count(); i++) {
        // 声明 cand：保存当前计算或界面状态
        const cand = nodes.nth(i)
        // 条件分支：DOM 查询、节点，按判定结果选择执行路径
        if (await cand.evaluate(el => el.matches('circle,rect') || !!el.querySelector('circle,rect'))) { node = cand; break }
      }
      // 条件分支：中文字段标签映射、节点，按判定结果选择执行路径
      if (!node) { check(`${c.label} 存在可拖动图形元素`, false); continue }
      // 声明 readPos：节点
      const readPos = () => node.evaluate(el => {
        // 声明 s：DOM 查询
        const s = el.matches('circle,rect') ? el : el.querySelector('circle,rect')
        // 返回return s ? (s.getAttribute('cx') ?? s.getAttribute('x') ?? '，交付给调用方或渲染层
        return s ? (s.getAttribute('cx') ?? s.getAttribute('x') ?? '') : ''
      })
      // 声明 before：保存当前计算或界面状态
      const before = await readPos()
      // 调用后端接口：节点，获取或写入真实数据
      await node.scrollIntoViewIfNeeded()
      // 声明 isShape：节点
      const isShape = await node.evaluate(el => el.matches('circle,rect'))
      // 声明 shape：节点
      const shape = isShape ? node : node.locator('circle,rect').first()
      // 声明 box：保存当前计算或界面状态
      const box = await shape.boundingBox()
      // 条件分支：if (box) {，按判定结果选择执行路径
      if (box) {
        // 声明 sx：保存当前计算或界面状态
        const sx = box.x + box.width / 2, sy = box.y + box.height / 2
        // 调用后端接口：页码，获取或写入真实数据
        await page.mouse.move(sx, sy)
        // 调用后端接口：页码，获取或写入真实数据
        await page.mouse.down()
        // 调用后端接口：页码，获取或写入真实数据
        await page.mouse.move(sx + 50, sy + 30, { steps: 8 })
        // 调用后端接口：页码，获取或写入真实数据
        await page.mouse.up()
        // 调用后端接口：页码，获取或写入真实数据
        await page.waitForTimeout(300)
      }
      // 声明 after：保存当前计算或界面状态
      const after = await readPos()
      // 处理中文字段标签映射
      check(`${c.label} 图形元素可拖动`, before !== after, `${before} -> ${after}`)
    }

    // 保存后重置清理
    const saveBtn = page.getByRole('button', { name: /保存/ })
    // 条件分支：页码，按判定结果选择执行路径
    if (await saveBtn.count()) { await saveBtn.first().click(); await page.waitForTimeout(500) }
    // 声明 resetBtn：名称、页码
    const resetBtn = page.getByRole('button', { name: /恢复原始/ })
    // 条件分支：页码，按判定结果选择执行路径
    if (await resetBtn.count()) { await resetBtn.first().click(); await page.waitForTimeout(400) }
    // 调用后端接口：编码、页码，获取或写入真实数据
    await page.screenshot({ path: `${OUT}/${c.code}.png`, fullPage: false })
  }

  // 处理check('无 JS 错误', jsErrors.length === 0, jsErrors.slice(0, 2).joi
  check('无 JS 错误', jsErrors.length === 0, jsErrors.slice(0, 2).join(' | '))
  // 声明 failed：保存当前计算或界面状态
  const failed = results.filter(r => !r.ok)
  // 处理控制台输出
  console.log(`=== CHECKS ${results.length - failed.length}/${results.length} ===`)
  // 条件分支：if (failed.length) process.exit(1)，按判定结果选择执行路径
  if (failed.length) process.exit(1)
// 处理} finally {
} finally {
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
  await resetAll() // 清理测试数据
}
