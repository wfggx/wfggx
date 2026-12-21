/**
 * PM 系统支撑线浏览器走查（真实数据）：
 * 登录页3D翻页 / 错误密码 / 登出 / 运维中心 / 问答助手 / 复核队列 / 裁剪包
 * 运行：node scripts/walkthrough/pm_browser_walk.mjs
 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = 'http://127.0.0.1:5173'
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const OUT = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-platform')
fs.mkdirSync(OUT, { recursive: true })
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push('CONSOLE: ' + m.text()) })
page.on('pageerror', e => errors.push('PAGEERROR: ' + String(e)))
const log = (...a) => console.log(...a)
const R = []
function rec(name, result, detail) { R.push({ name, result, detail }); log(`  [${result}] ${name} :: ${detail}`) }
async function shot(name) { await page.screenshot({ path: path.join(OUT, name + '.png'), fullPage: true }) }

try {
  // ========== 登录页 ==========
  log('\n===== 登录页 =====')
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(800)
  const bookCount = await page.locator('.openbook').count()
  const pageL = await page.locator('.ob-page-left').count()
  const pageR = await page.locator('.ob-page-right').count()
  const cover = await page.locator('.ob-cover').count()
  const tocRows = await page.locator('.ob-toc-row').count()
  // 检查 3D transform 与动画
  const animInfo = await page.evaluate(() => {
    const b = document.querySelector('.openbook-scene') || document.querySelector('.openbook')
    if (!b) return null
    const cs = getComputedStyle(b)
    const cover = document.querySelector('.ob-cover')
    const ccs = cover ? getComputedStyle(cover) : null
    return {
      shelfPerspective: cs.perspective, shelfTransformStyle: cs.transformStyle,
      coverTransform: ccs?.transform, coverAnimation: ccs?.animationName,
      coverAnimationDur: ccs?.animationDuration,
    }
  })
  rec('登录页3D立体书元素', bookCount && pageL && pageR && cover && tocRows ? '通过' : '失败',
      `openbook=${bookCount} left=${pageL} right=${pageR} cover=${cover} tocRows=${tocRows}`)
  log('  ANIM ' + JSON.stringify(animInfo))
  await shot('01-login-3d')

  // 错误密码
  await page.locator('input').first().fill('admin')
  await page.locator('input[type=password]').fill('WrongPass@123')
  await page.locator('button[type=submit]').click()
  await page.waitForTimeout(1200)
  const errText = await page.locator('.error-box').textContent().catch(() => '')
  const stillLogin = page.url().includes('/login')
  rec('错误密码提示', errText && stillLogin ? '通过' : '失败', `error="${errText?.trim()}" stillLogin=${stillLogin}`)
  await shot('02-login-error')

  // demo 账号登录
  await page.locator('.demo-account').click()
  const uVal = await page.locator('input').first().inputValue()
  const pVal = await page.locator('input[type=password]').inputValue()
  rec('演示账号一键填入', uVal === 'admin' && pVal ? '通过' : '失败', `u=${uVal} p=${pVal}`)
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  await page.waitForTimeout(600)
  rec('登录跳转', '通过', `url=${page.url()}`)
  const userChip = await page.locator('.user-chip').textContent().catch(() => '')
  rec('登录态用户信息', userChip.includes('admin') ? '通过' : '失败', `chip="${userChip?.trim()}"`)

  // ========== 运维中心 ==========
  log('\n===== 运维中心 /ops =====')
  await page.goto(`${BASE}/ops`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(1000)
  const kpis = await page.locator('.grid-kpi .kpi-card, .grid-kpi > *').allTextContents().catch(() => [])
  const auditRows = await page.locator('.data-table tbody tr').count()
  const pageTitle = await page.locator('.topbar-title').textContent()
  rec('运维中心-KPI卡', kpis.length >= 4 ? '通过' : '失败', `kpis=${JSON.stringify(kpis)}`)
  rec('运维中心-审计日志行数', auditRows === 50 ? '通过' : '失败', `rows=${auditRows}`)
  rec('运维中心-页面标题', pageTitle?.includes('运维') ? '通过' : '失败', `title=${pageTitle}`)
  await shot('03-ops-audit')

  // 备份 tab
  const tabBackup = page.locator('.tab', { hasText: '备份' }).first()
  await tabBackup.click(); await page.waitForTimeout(700)
  const backupEmpty = await page.locator('.empty').count()
  const backupRows = await page.locator('.data-table tbody tr, .data-view tbody tr').count()
  const backupTabText = await page.locator('.card').last().textContent()
  rec('运维中心-备份列表(API有7条)', backupEmpty === 0 && backupRows > 0 ? '通过' : '失败',
      `empty=${backupEmpty} rows=${backupRows} textHasDB=${/kg_/.test(backupTabText || '')}`)
  await shot('04-ops-backups')

  // 快照 tab
  const tabSnap = page.locator('.tab', { hasText: '快照' }).first()
  await tabSnap.click(); await page.waitForTimeout(700)
  const snapEmpty = await page.locator('.empty').count()
  const snapTabText = await page.locator('.card').last().textContent()
  rec('运维中心-指标快照(API有1条)', snapEmpty === 0 ? '通过' : '失败',
      `empty=${snapEmpty} text=${(snapTabText || '').trim().slice(0, 100)}`)
  await shot('05-ops-snapshots')

  // 审计筛选控件是否存在
  const auditTab = page.locator('.tab', { hasText: '审计日志' }).first()
  await auditTab.click(); await page.waitForTimeout(400)
  const inputsInCard = await page.locator('.card input, .card select').count()
  const pagerBtns = await page.locator('.card button', { hasText: /下一页|上一页|page/i }).count()
  rec('运维中心-审计筛选/分页控件', inputsInCard > 0 || pagerBtns > 0 ? '通过' : '失败',
      `inputs=${inputsInCard} pagerBtns=${pagerBtns}`)

  // ========== 问答助手 ==========
  log('\n===== 问答助手（悬浮入口） =====')
  const fab = page.locator('.chat-fab')
  rec('问答悬浮入口存在', await fab.count() ? '通过' : '失败', `fab=${await fab.count()}`)
  await fab.click(); await page.waitForTimeout(500)
  const panel = await page.locator('.chat-panel').count()
  rec('问答面板打开', panel ? '通过' : '失败', `panel=${panel}`)
  // 找一个输入框
  const chatInput = page.locator('.chat-panel input, .chat-panel textarea').first()
  const hasInput = await chatInput.count()
  if (hasInput) {
    await chatInput.fill('联合火力')
    await chatInput.press('Enter')
    await page.waitForTimeout(5000)
    const msgs = await page.locator('.chat-msg, .chat-message, .chat-bubble').allTextContents().catch(() => [])
    const panelText = await page.locator('.chat-panel').textContent()
    rec('问答-真实术语回答', /联合火力/.test(panelText || '') && msgs.length > 0 ? '通过' : '失败',
        `msgs=${msgs.length} hasTerm=${/联合火力/.test(panelText || '')}`)
  } else {
    rec('问答-输入框', '失败', 'no input found')
  }
  await shot('06-chat-panel')
  await fab.click(); await page.waitForTimeout(300) // 关闭

  // ========== 复核队列（在要素加工页 stage=review） ==========
  log('\n===== 复核队列 =====')
  await page.goto(`${BASE}/extraction`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(900)
  // 找 review 阶段按钮/页签
  const reviewStageBtn = page.locator('button, .tab, .stage', { hasText: /复核/ }).first()
  if (await reviewStageBtn.count()) {
    await reviewStageBtn.click(); await page.waitForTimeout(1000)
  }
  const reviewText = await page.locator('.content').textContent()
  const reviewTableRows = await page.locator('.content tbody tr').count()
  rec('复核队列面板', reviewTableRows > 0 || /复核|待审|approved|rejected/.test(reviewText || '') ? '通过' : '失败',
      `rows=${reviewTableRows}`)
  await shot('07-review-panel')

  // ========== 裁剪包（在影响分析页 delivery tab） ==========
  log('\n===== 裁剪包/子集 =====')
  await page.goto(`${BASE}/impact`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(900)
  const deliveryTab = page.locator('button, .tab', { hasText: /交付|裁剪|子集/ }).first()
  if (await deliveryTab.count()) {
    await deliveryTab.click(); await page.waitForTimeout(1200)
  }
  const subsetText = await page.locator('.content').textContent()
  const subsetRows = await page.locator('.content tbody tr').count()
  rec('裁剪包面板', subsetRows > 0 || /裁剪包|子集|导出/.test(subsetText || '') ? '通过' : '失败',
      `rows=${subsetRows}`)
  await shot('08-subset-panel')

  // ========== 登出 ==========
  log('\n===== 登出 =====')
  const logoutBtn = page.locator('button[title="退出登录"], button[title*="登出"]').first()
  if (await logoutBtn.count()) {
    await logoutBtn.click(); await page.waitForTimeout(800)
  }
  rec('登出跳转登录页', page.url().includes('/login') ? '通过' : '失败', `url=${page.url()}`)

  // ========== console 错误 ==========
  log('\n===== Console 错误 =====')
  rec('Console无错误', errors.length === 0 ? '通过' : '失败', `count=${errors.length} sample=${JSON.stringify(errors.slice(0, 5))}`)

} catch (e) {
  log('FATAL', e)
  rec('走查脚本执行', '失败', String(e))
} finally {
  fs.writeFileSync(path.join(OUT, 'pm_browser_result.json'), JSON.stringify({ results: R, errors }, null, 2))
  await browser.close()
  log('\nDONE. screenshot dir=', OUT)
}
