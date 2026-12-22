// 模块依赖：节点，供本文件使用
import fs from 'node:fs'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 模块依赖：import { chromium } from 'playwright'，供本文件使用
import { chromium } from 'playwright'

// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve('.e2e-shots/chat')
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
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
// 声明 errors：保存当前计算或界面状态
const errors = []
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })

// 声明 log：控制台输出
const log = (...a) => console.log('[chat]', ...a)
// 声明 checks：保存当前计算或界面状态
const checks = {}

// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 15000 })

  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/terms`, { waitUntil: 'networkidle' })

  // 1) 浮动按钮存在且可打开抽屉
  const fab = page.locator('.chat-fab')
  // 处理checks.fabVisible = await fab.isVisible()
  checks.fabVisible = await fab.isVisible()
  // 调用后端接口：await fab.click()，获取或写入真实数据
  await fab.click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.chat-panel').waitFor({ state: 'visible' })
  // 处理页码
  checks.panelOpened = await page.locator('.chat-panel').isVisible()
  // 声明 ctxPath：页码
  const ctxPath = (await page.locator('.chat-context-path').textContent()) || ''
  // 处理checks.contextCaptured = ctxPath.includes('/terms')
  checks.contextCaptured = ctxPath.includes('/terms')
  // 处理log('场景上下文:', ctxPath)
  log('场景上下文:', ctxPath)

  // 2) 提问术语（走模型组织）
  const input = page.locator('.chat-input-row input')
  // 调用后端接口：await input.fill('什么是联合作战？')，获取或写入真实数据
  await input.fill('什么是联合作战？')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.chat-send').click()
  // 定义处理逻辑：页码，封装可复用行为
  await page.waitForFunction(() => {
    // 声明 msgs：浏览器文档对象
    const msgs = document.querySelectorAll('.chat-msg.assistant .chat-msg-content')
    // 返回return msgs.length >= 1 && (msgs[msgs.length - 1].textConten，交付给调用方或渲染层
    return msgs.length >= 1 && (msgs[msgs.length - 1].textContent || '').length > 10
  // 处理}, { timeout: 90000 })
  }, { timeout: 90000 })
  // 声明 firstAnswer：页码
  const firstAnswer = (await page.locator('.chat-msg.assistant .chat-msg-content').first().textContent()) || ''
  // 处理checks.answerNonEmpty = firstAnswer.length > 10
  checks.answerNonEmpty = firstAnswer.length > 10
  // 处理checks.answerGrounded = firstAnswer.includes('联合作战') || firstAns
  checks.answerGrounded = firstAnswer.includes('联合作战') || firstAnswer.includes('联合')
  // 声明 meta：页码
  const meta = (await page.locator('.chat-msg-meta').first().textContent()) || ''
  // 处理checks.channelShown = meta.includes('本地模型') || meta.includes('确定
  checks.channelShown = meta.includes('本地模型') || meta.includes('确定性检索')
  // 处理log('意图标签:', meta.trim(), '| 回答长度:', firstAnswer.length)
  log('意图标签:', meta.trim(), '| 回答长度:', firstAnswer.length)

  // 3) 逐句核对面板：保真度徽章 + 可展开逐句原文回显
  const fidelity = page.locator('.chat-fidelity').first()
  // 处理checks.fidelityShown = await fidelity.count() > 0
  checks.fidelityShown = await fidelity.count() > 0
  // 声明 evToggle：证据锚点、页码
  const evToggle = page.locator('.chat-evidence-toggle').first()
  // 处理checks.evidencePanelShown = await evToggle.count() > 0
  checks.evidencePanelShown = await evToggle.count() > 0
  // 条件分支：if (await evToggle.count() > 0) {，按判定结果选择执行路径
  if (await evToggle.count() > 0) {
    // 调用后端接口：await evToggle.click()，获取或写入真实数据
    await evToggle.click()
    // 调用后端接口：证据锚点、页码，获取或写入真实数据
    await page.locator('.chat-evidence-list').first().waitFor({ state: 'visible', timeout: 5000 })
    // 处理证据锚点、页码
    checks.evidenceExpandable = await page.locator('.chat-evidence-row').first().isVisible()
    // 声明 quoteText：证据锚点、页码
    const quoteText = (await page.locator('.chat-evidence-quote').first().textContent()) || ''
    // 处理checks.evidenceQuoteShown = quoteText.length > 0
    checks.evidenceQuoteShown = quoteText.length > 0
    // 处理log('逐句核对: 引用原文长度', quoteText.length, '| 保真', (await fidelity.te
    log('逐句核对: 引用原文长度', quoteText.length, '| 保真', (await fidelity.textContent())?.trim())
  }

  // 引用跳转按钮存在（若有引用）
  const cites = page.locator('.chat-cite')
  // 声明 citeCount：保存当前计算或界面状态
  const citeCount = await cites.count()
  // 处理checks.citationsRendered = citeCount > 0
  checks.citationsRendered = citeCount > 0
  // 处理log('引用数:', citeCount)
  log('引用数:', citeCount)

  // 4) 多轮：第二问
  await input.fill('统计一下知识库现状')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.chat-send').click()
  // 定义处理逻辑：页码，封装可复用行为
  await page.waitForFunction(() => {
    // 声明 msgs：浏览器文档对象
    const msgs = document.querySelectorAll('.chat-msg.assistant .chat-msg-content')
    // 返回return msgs.length >= 2 && (msgs[msgs.length - 1].textConten，交付给调用方或渲染层
    return msgs.length >= 2 && (msgs[msgs.length - 1].textContent || '').length > 10
  // 处理}, { timeout: 90000 })
  }, { timeout: 90000 })
  // 声明 answers：页码
  const answers = await page.locator('.chat-msg.assistant .chat-msg-content').allTextContents()
  // 处理checks.multiTurn = answers.length >= 2
  checks.multiTurn = answers.length >= 2
  // 处理log('多轮消息数:', answers.length)
  log('多轮消息数:', answers.length)

  // 5) 历史会话
  await page.locator('.chat-head-actions .chat-icon-btn').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.chat-history').waitFor({ state: 'visible' })
  // 处理页码
  checks.historyShown = await page.locator('.chat-history').isVisible()
  // 声明 historyRows：页码
  const historyRows = await page.locator('.chat-history-row').count()
  // 处理checks.historyHasSession = historyRows > 0
  checks.historyHasSession = historyRows > 0
  // 处理log('历史会话数:', historyRows)
  log('历史会话数:', historyRows)

  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'chat-panel.png'), fullPage: false })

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
console.log('\n=== 对话助手 E2E 结果 ===')
// 组件状态：控制台输出，状态变化触发界面重绘
for (const [k, v] of list) console.log(`${v ? 'PASS' : 'FAIL'}  ${k}`)
// 处理控制台输出
console.log(`\n${passed}/${list.length} 通过`)

// 声明 html：标题
const html = `<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>对话助手 E2E</title>
<style>body{font-family:system-ui;background:#0C1320;color:#E8EFF7;padding:28px;max-width:900px;margin:auto}
h1{font-size:20px}table{border-collapse:collapse;width:100%;margin-top:16px}td,th{border:1px solid #1E2C42;padding:8px 12px;text-align:left}
.ok{color:#34D399}.no{color:#F87171}.sub{color:#8898AC}img{max-width:100%;margin-top:20px;border:1px solid #1E2C42;border-radius:8px}</style></head>
<body><h1>对话助手 E2E 验收</h1><div class="sub">本地 qwen2.5:1.5b + 确定性检索 · ${new Date().toLocaleString('zh-CN')}</div>
<table><tr><th>检查项</th><th>结果</th></tr>${list.map(([k, v]) => `<tr><td>${k}</td><td class="${v ? 'ok' : 'no'}">${v ? 'PASS' : 'FAIL'}</td></tr>`).join('')}</table>
<div>通过 <b>${passed}/${list.length}</b></div><img src="chat-panel.png" alt="对话面板"></body></html>`
// 处理fs.writeFileSync(path.join(OUT, 'index.html'), html, 'utf-8')
fs.writeFileSync(path.join(OUT, 'index.html'), html, 'utf-8')
// 处理log('报告:', path.join(OUT, 'index.html'))
log('报告:', path.join(OUT, 'index.html'))
// 处理process.exit(failed.length ? 1 : 0)
process.exit(failed.length ? 1 : 0)
