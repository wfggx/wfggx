/**
 * PM 系统支撑线浏览器走查（真实数据）：
 * 登录页3D翻页 / 错误密码 / 登出 / 运维中心 / 问答助手 / 复核队列 / 裁剪包
 * 运行：node scripts/walkthrough/pm_browser_walk.mjs
 */
// 模块依赖：import { chromium } from 'playwright'，供本文件使用
import { chromium } from 'playwright'
// 模块依赖：节点，供本文件使用
import fs from 'node:fs'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 模块依赖：节点，供本文件使用
import { fileURLToPath } from 'node:url'

// 声明 SCRIPT_DIR：保存当前计算或界面状态
const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-platform')
// 处理fs.mkdirSync(OUT, { recursive: true })
fs.mkdirSync(OUT, { recursive: true })
// 声明 launchOpts：保存当前计算或界面状态
const launchOpts = { headless: true }
// 条件分支：if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROM，按判定结果选择执行路径
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch(launchOpts)
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push('CONSOLE: ' + m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push('PAGEERROR: ' + String(e)))
// 声明 log：控制台输出
const log = (...a) => console.log(...a)
// 声明 R：保存当前计算或界面状态
const R = []
// 定义处理逻辑：函数要素、结果、名称，封装可复用行为
function rec(name, result, detail) { R.push({ name, result, detail }); log(`  [${result}] ${name} :: ${detail}`) }
// 定义处理逻辑：函数要素、名称、页码，封装可复用行为
async function shot(name) { await page.screenshot({ path: path.join(OUT, name + '.png'), fullPage: true }) }

// 异常保护：try {，避免界面崩溃
try {
  // ========== 登录页 ==========
  log('\n===== 登录页 =====')
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(800)
  // 声明 bookCount：页码
  const bookCount = await page.locator('.openbook').count()
  // 声明 pageL：页码
  const pageL = await page.locator('.ob-page-left').count()
  // 声明 pageR：页码
  const pageR = await page.locator('.ob-page-right').count()
  // 声明 cover：页码
  const cover = await page.locator('.ob-cover').count()
  // 声明 tocRows：页码
  const tocRows = await page.locator('.ob-toc-row').count()
  // 检查 3D transform 与动画
  const animInfo = await page.evaluate(() => {
    // 声明 b：DOM 查询、浏览器文档对象
    const b = document.querySelector('.openbook-scene') || document.querySelector('.openbook')
    // 条件分支：if (!b) return null，按判定结果选择执行路径
    if (!b) return null
    // 声明 cs：保存当前计算或界面状态
    const cs = getComputedStyle(b)
    // 声明 cover：DOM 查询、浏览器文档对象
    const cover = document.querySelector('.ob-cover')
    // 声明 ccs：保存当前计算或界面状态
    const ccs = cover ? getComputedStyle(cover) : null
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理shelfPerspective: cs.perspective, shelfTransformStyle: cs.transf
      shelfPerspective: cs.perspective, shelfTransformStyle: cs.transformStyle,
      // 处理coverTransform: ccs?.transform, coverAnimation: ccs?.animationNa
      coverTransform: ccs?.transform, coverAnimation: ccs?.animationName,
      // 处理coverAnimationDur: ccs?.animationDuration,
      coverAnimationDur: ccs?.animationDuration,
    }
  })
  // 处理rec('登录页3D立体书元素', bookCount && pageL && pageR && cover && tocRow
  rec('登录页3D立体书元素', bookCount && pageL && pageR && cover && tocRows ? '通过' : '失败',
      // 处理`openbook=${bookCount} left=${pageL} right=${pageR} cover=${cove
      `openbook=${bookCount} left=${pageL} right=${pageR} cover=${cover} tocRows=${tocRows}`)
  // 处理JSON 编解码
  log('  ANIM ' + JSON.stringify(animInfo))
  // 调用后端接口：await shot('01-login-3d')，获取或写入真实数据
  await shot('01-login-3d')

  // 错误密码
  await page.locator('input').first().fill('admin')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('input[type=password]').fill('WrongPass@123')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1200)
  // 声明 errText：页码
  const errText = await page.locator('.error-box').textContent().catch(() => '')
  // 声明 stillLogin：页码
  const stillLogin = page.url().includes('/login')
  // 处理rec('错误密码提示', errText && stillLogin ? '通过' : '失败', `error="${err
  rec('错误密码提示', errText && stillLogin ? '通过' : '失败', `error="${errText?.trim()}" stillLogin=${stillLogin}`)
  // 调用后端接口：await shot('02-login-error')，获取或写入真实数据
  await shot('02-login-error')

  // demo 账号登录
  await page.locator('.demo-account').click()
  // 声明 uVal：页码
  const uVal = await page.locator('input').first().inputValue()
  // 声明 pVal：页码
  const pVal = await page.locator('input[type=password]').inputValue()
  // 处理rec('演示账号一键填入', uVal === 'admin' && pVal ? '通过' : '失败', `u=${uVa
  rec('演示账号一键填入', uVal === 'admin' && pVal ? '通过' : '失败', `u=${uVal} p=${pVal}`)
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'), { timeout: 15000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理页码
  rec('登录跳转', '通过', `url=${page.url()}`)
  // 声明 userChip：页码
  const userChip = await page.locator('.user-chip').textContent().catch(() => '')
  // 处理rec('登录态用户信息', userChip.includes('admin') ? '通过' : '失败', `chip="
  rec('登录态用户信息', userChip.includes('admin') ? '通过' : '失败', `chip="${userChip?.trim()}"`)

  // ========== 运维中心 ==========
  log('\n===== 运维中心 /ops =====')
  // 调用后端接口：页码、运行指标，获取或写入真实数据
  await page.goto(`${BASE}/ops`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1000)
  // 声明 kpis：页码
  const kpis = await page.locator('.grid-kpi .kpi-card, .grid-kpi > *').allTextContents().catch(() => [])
  // 声明 auditRows：页码
  const auditRows = await page.locator('.data-table tbody tr').count()
  // 声明 pageTitle：标题、页码
  const pageTitle = await page.locator('.topbar-title').textContent()
  // 处理JSON 编解码
  rec('运维中心-KPI卡', kpis.length >= 4 ? '通过' : '失败', `kpis=${JSON.stringify(kpis)}`)
  // 处理rec('运维中心-审计日志行数', auditRows === 50 ? '通过' : '失败', `rows=${audit
  rec('运维中心-审计日志行数', auditRows === 50 ? '通过' : '失败', `rows=${auditRows}`)
  // 处理标题
  rec('运维中心-页面标题', pageTitle?.includes('运维') ? '通过' : '失败', `title=${pageTitle}`)
  // 调用后端接口：审计、运行指标，获取或写入真实数据
  await shot('03-ops-audit')

  // 备份 tab
  const tabBackup = page.locator('.tab', { hasText: '备份' }).first()
  // 调用后端接口：页码，获取或写入真实数据
  await tabBackup.click(); await page.waitForTimeout(700)
  // 声明 backupEmpty：页码
  const backupEmpty = await page.locator('.empty').count()
  // 声明 backupRows：页码、视图
  const backupRows = await page.locator('.data-table tbody tr, .data-view tbody tr').count()
  // 声明 backupTabText：页码
  const backupTabText = await page.locator('.card').last().textContent()
  // 处理rec('运维中心-备份列表(API有7条)', backupEmpty === 0 && backupRows > 0 ? '
  rec('运维中心-备份列表(API有7条)', backupEmpty === 0 && backupRows > 0 ? '通过' : '失败',
      // 处理`empty=${backupEmpty} rows=${backupRows} textHasDB=${/kg_/.test(
      `empty=${backupEmpty} rows=${backupRows} textHasDB=${/kg_/.test(backupTabText || '')}`)
  // 调用后端接口：运行指标，获取或写入真实数据
  await shot('04-ops-backups')

  // 快照 tab
  const tabSnap = page.locator('.tab', { hasText: '快照' }).first()
  // 调用后端接口：页码，获取或写入真实数据
  await tabSnap.click(); await page.waitForTimeout(700)
  // 声明 snapEmpty：页码
  const snapEmpty = await page.locator('.empty').count()
  // 声明 snapTabText：页码
  const snapTabText = await page.locator('.card').last().textContent()
  // 处理rec('运维中心-指标快照(API有1条)', snapEmpty === 0 ? '通过' : '失败',
  rec('运维中心-指标快照(API有1条)', snapEmpty === 0 ? '通过' : '失败',
      // 处理`empty=${snapEmpty} text=${(snapTabText || '').trim().slice(0, 1
      `empty=${snapEmpty} text=${(snapTabText || '').trim().slice(0, 100)}`)
  // 调用后端接口：运行指标，获取或写入真实数据
  await shot('05-ops-snapshots')

  // 审计筛选控件是否存在
  const auditTab = page.locator('.tab', { hasText: '审计日志' }).first()
  // 调用后端接口：页码，获取或写入真实数据
  await auditTab.click(); await page.waitForTimeout(400)
  // 声明 inputsInCard：页码
  const inputsInCard = await page.locator('.card input, .card select').count()
  // 声明 pagerBtns：页码
  const pagerBtns = await page.locator('.card button', { hasText: /下一页|上一页|page/i }).count()
  // 处理rec('运维中心-审计筛选/分页控件', inputsInCard > 0 || pagerBtns > 0 ? '通过' :
  rec('运维中心-审计筛选/分页控件', inputsInCard > 0 || pagerBtns > 0 ? '通过' : '失败',
      // 处理`inputs=${inputsInCard} pagerBtns=${pagerBtns}`)
      `inputs=${inputsInCard} pagerBtns=${pagerBtns}`)

  // ========== 问答助手 ==========
  log('\n===== 问答助手（悬浮入口） =====')
  // 声明 fab：页码
  const fab = page.locator('.chat-fab')
  // 处理rec('问答悬浮入口存在', await fab.count() ? '通过' : '失败', `fab=${await fa
  rec('问答悬浮入口存在', await fab.count() ? '通过' : '失败', `fab=${await fab.count()}`)
  // 调用后端接口：页码，获取或写入真实数据
  await fab.click(); await page.waitForTimeout(500)
  // 声明 panel：页码
  const panel = await page.locator('.chat-panel').count()
  // 处理rec('问答面板打开', panel ? '通过' : '失败', `panel=${panel}`)
  rec('问答面板打开', panel ? '通过' : '失败', `panel=${panel}`)
  // 找一个输入框
  const chatInput = page.locator('.chat-panel input, .chat-panel textarea').first()
  // 声明 hasInput：保存当前计算或界面状态
  const hasInput = await chatInput.count()
  // 条件分支：if (hasInput) {，按判定结果选择执行路径
  if (hasInput) {
    // 调用后端接口：await chatInput.fill('联合火力')，获取或写入真实数据
    await chatInput.fill('联合火力')
    // 调用后端接口：await chatInput.press('Enter')，获取或写入真实数据
    await chatInput.press('Enter')
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(5000)
    // 声明 msgs：页码
    const msgs = await page.locator('.chat-msg, .chat-message, .chat-bubble').allTextContents().catch(() => [])
    // 声明 panelText：页码
    const panelText = await page.locator('.chat-panel').textContent()
    // 处理rec('问答-真实术语回答', /联合火力/.test(panelText || '') && msgs.length > 0
    rec('问答-真实术语回答', /联合火力/.test(panelText || '') && msgs.length > 0 ? '通过' : '失败',
        // 处理`msgs=${msgs.length} hasTerm=${/联合火力/.test(panelText || '')}`)
        `msgs=${msgs.length} hasTerm=${/联合火力/.test(panelText || '')}`)
  // 处理} else {
  } else {
    // 处理rec('问答-输入框', '失败', 'no input found')
    rec('问答-输入框', '失败', 'no input found')
  }
  // 调用后端接口：await shot('06-chat-panel')，获取或写入真实数据
  await shot('06-chat-panel')
  await fab.click(); await page.waitForTimeout(300) // 关闭

  // ========== 复核队列（在要素加工页 stage=review） ==========
  log('\n===== 复核队列 =====')
  // 调用后端接口：要素抽取、页码，获取或写入真实数据
  await page.goto(`${BASE}/extraction`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 找 review 阶段按钮/页签
  const reviewStageBtn = page.locator('button, .tab, .stage', { hasText: /复核/ }).first()
  // 条件分支：if (await reviewStageBtn.count()) {，按判定结果选择执行路径
  if (await reviewStageBtn.count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await reviewStageBtn.click(); await page.waitForTimeout(1000)
  }
  // 声明 reviewText：页码
  const reviewText = await page.locator('.content').textContent()
  // 声明 reviewTableRows：页码
  const reviewTableRows = await page.locator('.content tbody tr').count()
  // 处理rec('复核队列面板', reviewTableRows > 0 || /复核|待审|approved|rejected/.t
  rec('复核队列面板', reviewTableRows > 0 || /复核|待审|approved|rejected/.test(reviewText || '') ? '通过' : '失败',
      // 处理`rows=${reviewTableRows}`)
      `rows=${reviewTableRows}`)
  // 调用后端接口：复核，获取或写入真实数据
  await shot('07-review-panel')

  // ========== 裁剪包（在影响分析页 delivery tab） ==========
  log('\n===== 裁剪包/子集 =====')
  // 调用后端接口：影响分析、页码，获取或写入真实数据
  await page.goto(`${BASE}/impact`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 deliveryTab：页码
  const deliveryTab = page.locator('button, .tab', { hasText: /交付|裁剪|子集/ }).first()
  // 条件分支：if (await deliveryTab.count()) {，按判定结果选择执行路径
  if (await deliveryTab.count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await deliveryTab.click(); await page.waitForTimeout(1200)
  }
  // 声明 subsetText：页码
  const subsetText = await page.locator('.content').textContent()
  // 声明 subsetRows：页码
  const subsetRows = await page.locator('.content tbody tr').count()
  // 处理rec('裁剪包面板', subsetRows > 0 || /裁剪包|子集|导出/.test(subsetText || ''
  rec('裁剪包面板', subsetRows > 0 || /裁剪包|子集|导出/.test(subsetText || '') ? '通过' : '失败',
      // 处理`rows=${subsetRows}`)
      `rows=${subsetRows}`)
  // 调用后端接口：视图子集，获取或写入真实数据
  await shot('08-subset-panel')

  // ========== 登出 ==========
  log('\n===== 登出 =====')
  // 声明 logoutBtn：标题、页码
  const logoutBtn = page.locator('button[title="退出登录"], button[title*="登出"]').first()
  // 条件分支：if (await logoutBtn.count()) {，按判定结果选择执行路径
  if (await logoutBtn.count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await logoutBtn.click(); await page.waitForTimeout(800)
  }
  // 处理页码
  rec('登出跳转登录页', page.url().includes('/login') ? '通过' : '失败', `url=${page.url()}`)

  // ========== console 错误 ==========
  log('\n===== Console 错误 =====')
  // 处理JSON 编解码
  rec('Console无错误', errors.length === 0 ? '通过' : '失败', `count=${errors.length} sample=${JSON.stringify(errors.slice(0, 5))}`)

// 处理} catch (e) {
} catch (e) {
  // 处理log('FATAL', e)
  log('FATAL', e)
  // 处理字符串工具
  rec('走查脚本执行', '失败', String(e))
// 处理} finally {
} finally {
  // 处理JSON 编解码
  fs.writeFileSync(path.join(OUT, 'pm_browser_result.json'), JSON.stringify({ results: R, errors }, null, 2))
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
  // 处理log('\nDONE. screenshot dir=', OUT)
  log('\nDONE. screenshot dir=', OUT)
}
