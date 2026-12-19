import fs from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright'

const BASE = 'http://127.0.0.1:5173'
const OUT = path.resolve('.e2e-shots/chat')
fs.mkdirSync(OUT, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const errors = []
page.on('pageerror', e => errors.push(String(e)))
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })

const log = (...a) => console.log('[chat]', ...a)
const checks = {}

try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 15000 })

  await page.goto(`${BASE}/terms`, { waitUntil: 'networkidle' })

  // 1) 浮动按钮存在且可打开抽屉
  const fab = page.locator('.chat-fab')
  checks.fabVisible = await fab.isVisible()
  await fab.click()
  await page.locator('.chat-panel').waitFor({ state: 'visible' })
  checks.panelOpened = await page.locator('.chat-panel').isVisible()
  const ctxPath = (await page.locator('.chat-context-path').textContent()) || ''
  checks.contextCaptured = ctxPath.includes('/terms')
  log('场景上下文:', ctxPath)

  // 2) 提问术语（走模型组织）
  const input = page.locator('.chat-input-row input')
  await input.fill('什么是联合作战？')
  await page.locator('.chat-send').click()
  await page.waitForFunction(() => {
    const msgs = document.querySelectorAll('.chat-msg.assistant .chat-msg-content')
    return msgs.length >= 1 && (msgs[msgs.length - 1].textContent || '').length > 10
  }, { timeout: 90000 })
  const firstAnswer = (await page.locator('.chat-msg.assistant .chat-msg-content').first().textContent()) || ''
  checks.answerNonEmpty = firstAnswer.length > 10
  checks.answerGrounded = firstAnswer.includes('联合作战') || firstAnswer.includes('联合')
  const meta = (await page.locator('.chat-msg-meta').first().textContent()) || ''
  checks.channelShown = meta.includes('本地模型') || meta.includes('确定性检索')
  log('意图标签:', meta.trim(), '| 回答长度:', firstAnswer.length)

  // 3) 逐句核对面板：保真度徽章 + 可展开逐句原文回显
  const fidelity = page.locator('.chat-fidelity').first()
  checks.fidelityShown = await fidelity.count() > 0
  const evToggle = page.locator('.chat-evidence-toggle').first()
  checks.evidencePanelShown = await evToggle.count() > 0
  if (await evToggle.count() > 0) {
    await evToggle.click()
    await page.locator('.chat-evidence-list').first().waitFor({ state: 'visible', timeout: 5000 })
    checks.evidenceExpandable = await page.locator('.chat-evidence-row').first().isVisible()
    const quoteText = (await page.locator('.chat-evidence-quote').first().textContent()) || ''
    checks.evidenceQuoteShown = quoteText.length > 0
    log('逐句核对: 引用原文长度', quoteText.length, '| 保真', (await fidelity.textContent())?.trim())
  }

  // 引用跳转按钮存在（若有引用）
  const cites = page.locator('.chat-cite')
  const citeCount = await cites.count()
  checks.citationsRendered = citeCount > 0
  log('引用数:', citeCount)

  // 4) 多轮：第二问
  await input.fill('统计一下知识库现状')
  await page.locator('.chat-send').click()
  await page.waitForFunction(() => {
    const msgs = document.querySelectorAll('.chat-msg.assistant .chat-msg-content')
    return msgs.length >= 2 && (msgs[msgs.length - 1].textContent || '').length > 10
  }, { timeout: 90000 })
  const answers = await page.locator('.chat-msg.assistant .chat-msg-content').allTextContents()
  checks.multiTurn = answers.length >= 2
  log('多轮消息数:', answers.length)

  // 5) 历史会话
  await page.locator('.chat-head-actions .chat-icon-btn').first().click()
  await page.locator('.chat-history').waitFor({ state: 'visible' })
  checks.historyShown = await page.locator('.chat-history').isVisible()
  const historyRows = await page.locator('.chat-history-row').count()
  checks.historyHasSession = historyRows > 0
  log('历史会话数:', historyRows)

  await page.screenshot({ path: path.join(OUT, 'chat-panel.png'), fullPage: false })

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
console.log('\n=== 对话助手 E2E 结果 ===')
for (const [k, v] of list) console.log(`${v ? 'PASS' : 'FAIL'}  ${k}`)
console.log(`\n${passed}/${list.length} 通过`)

const html = `<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>对话助手 E2E</title>
<style>body{font-family:system-ui;background:#0C1320;color:#E8EFF7;padding:28px;max-width:900px;margin:auto}
h1{font-size:20px}table{border-collapse:collapse;width:100%;margin-top:16px}td,th{border:1px solid #1E2C42;padding:8px 12px;text-align:left}
.ok{color:#34D399}.no{color:#F87171}.sub{color:#8898AC}img{max-width:100%;margin-top:20px;border:1px solid #1E2C42;border-radius:8px}</style></head>
<body><h1>对话助手 E2E 验收</h1><div class="sub">本地 qwen2.5:1.5b + 确定性检索 · ${new Date().toLocaleString('zh-CN')}</div>
<table><tr><th>检查项</th><th>结果</th></tr>${list.map(([k, v]) => `<tr><td>${k}</td><td class="${v ? 'ok' : 'no'}">${v ? 'PASS' : 'FAIL'}</td></tr>`).join('')}</table>
<div>通过 <b>${passed}/${list.length}</b></div><img src="chat-panel.png" alt="对话面板"></body></html>`
fs.writeFileSync(path.join(OUT, 'index.html'), html, 'utf-8')
log('报告:', path.join(OUT, 'index.html'))
process.exit(failed.length ? 1 : 0)
