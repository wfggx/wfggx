// 模块依赖：import { chromium } from 'playwright'，供本文件使用
import { chromium } from 'playwright'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 模块依赖：节点，供本文件使用
import { fileURLToPath } from 'node:url'

// 声明 SCRIPT_DIR：保存当前计算或界面状态
const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'

// 声明 results：保存当前计算或界面状态
const results = []
// 定义处理逻辑：函数要素、名称，封装可复用行为
function check(name, ok, detail = '') {
  // 处理名称
  results.push({ name, ok, detail })
  // 处理控制台输出、名称
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ' :: ' + detail : ''}`)
}

// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
// 声明 页码：页码
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
// 处理控制台输出、字符串工具、页码
page.on('pageerror', e => console.log('PAGEERR', String(e)))
// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'))

  // 逐视图验证标准形式渲染
  const cases = [
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'OV-3', label: '矩阵', probe: 'table.data-table', text: '强支撑' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'OV-6c', label: '序列图', probe: 'svg', text: 'T+0min' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'OV-4', label: '组织结构图', probe: 'svg', text: '' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'SV-8', label: '时序图', probe: 'svg', text: 'T+2' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'SV-1', label: '关联关系图', probe: 'svg', text: '指挥节点' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'OV-5a', label: '分解树', probe: 'svg', text: '' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'OV-6b', label: '状态机图', probe: 'svg', text: '待命' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'DIV-1', label: '实体关系图', probe: 'svg', text: '作战部队' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'SV-4', label: '活动流图', probe: 'svg', text: '占领集结地域' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'AV-2', label: '表格', probe: 'table.data-table', text: '集成字典' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'CV-7', label: '缺口矩阵', probe: 'table.data-table', text: '强支撑' },
    // 表达式/配置：中文字段标签映射、编码，绑定数据与事件
    { code: 'SvcV-3b', label: '缺口矩阵', probe: 'table.data-table', text: '强支撑' },
  ]
  // 遍历处理：for (const c of cases) {，逐项生成或校验结果
  for (const c of cases) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.goto(`${BASE}/views`, { waitUntil: 'domcontentloaded' })
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForSelector('table.data-table tbody tr', { timeout: 15000 })
    // 调用后端接口：编码、页码，获取或写入真实数据
    await page.locator('tr', { hasText: c.code }).first().click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(500)
    // 声明 badge：页码
    const badge = await page.locator('.badge').filter({ hasText: '标准形式' }).first().innerText().catch(() => '')
    // 声明 bodyText：页码、请求体
    const bodyText = await page.locator('body').innerText()
    // 声明 hasProbe：页码
    const hasProbe = await page.locator(c.probe).count() > 0
    // 声明 hasText：保存当前计算或界面状态
    const hasText = bodyText.includes(c.text)
    // 处理中文字段标签映射、编码
    check(`${c.code} ${c.label} 渲染`, hasProbe && hasText, `badge=${badge} probe=${hasProbe} text=${hasText}`)
  }

  // 形式标签分布：53 视图列表里应能看到多种形式
  const formLabels = new Set()
  // 声明 rows：页码
  const rows = await page.locator('table.data-table tbody tr').count()
  // 声明 i：保存当前计算或界面状态
  for (let i = 0; i < rows; i++) {
    // 声明 tds：页码
    const tds = await page.locator('table.data-table tbody tr').nth(i).locator('td')
    // 条件分支：if (await tds.count() >= 3) formLabels.add((await tds.nth(2)，按判定结果选择执行路径
    if (await tds.count() >= 3) formLabels.add((await tds.nth(2).innerText()).trim())
  }
  // 处理check('视图列表展示标准形式', formLabels.size >= 8, `forms=${[...formLabel
  check('视图列表展示标准形式', formLabels.size >= 8, `forms=${[...formLabels].join(',')}`)

  // 序列图流转
  await page.locator('tr', { hasText: 'OV-6c' }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 声明 playBtn：名称、页码
  const playBtn = page.getByRole('button', { name: '播放流转' })
  // 条件分支：if (await playBtn.count()) {，按判定结果选择执行路径
  if (await playBtn.count()) {
    // 调用后端接口：await playBtn.click()，获取或写入真实数据
    await playBtn.click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(1300)
    // 声明 step：页码
    const step = await page.locator('.badge').filter({ hasText: '步骤' }).first().innerText()
    // 处理check('序列图流转播放', /步骤\s*[1-9]/.test(step), step)
    check('序列图流转播放', /步骤\s*[1-9]/.test(step), step)
  // 处理} else {
  } else {
    // 处理check('序列图流转按钮存在', false, '未找到播放按钮')
    check('序列图流转按钮存在', false, '未找到播放按钮')
  }

  // 处理控制台输出
  console.log(`=== CHECKS ${results.filter(r => r.ok).length}/${results.length} ===`)
// 处理} finally {
} finally {
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
// 声明 failed：保存当前计算或界面状态
const failed = results.filter(r => !r.ok)
// 条件分支：if (failed.length) process.exit(1)，按判定结果选择执行路径
if (failed.length) process.exit(1)
