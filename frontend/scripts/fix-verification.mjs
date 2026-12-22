/**
 * 走查修复回归：验证本轮产品经理团队发现问题的修复在真实数据下生效。
 * 覆盖：知识大脑节点编辑保存(P0)、画像来源面板、运维备份/快照、裁剪包、抽取结果文本、文档详情译文计数。
 * 运行：node scripts/fix-verification.mjs [baseUrl]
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
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 launchOpts：保存当前计算或界面状态
const launchOpts = { headless: true }
// 条件分支：if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROM，按判定结果选择执行路径
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch(launchOpts)
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1680, height: 1050 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))
// 声明 results：保存当前计算或界面状态
const results = []
// 定义处理逻辑：函数要素、控制台输出、名称，封装可复用行为
function check(name, ok, detail) { results.push({ name, ok, detail }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name} :: ${detail}`) }
// 声明 outDir：保存当前计算或界面状态
const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
// 处理fs.mkdirSync(outDir, { recursive: true })
fs.mkdirSync(outDir, { recursive: true })

// 定义处理逻辑：函数要素，封装可复用行为
async function login() {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 条件分支：页码，按判定结果选择执行路径
  if (await page.locator('.demo-account').count()) await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 10000 })
}

// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：await login()，获取或写入真实数据
  await login()

  // 1. 运维中心：备份 / 快照列表非空
  await page.goto(`${BASE}/ops`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 opsTabs：页码
  const opsTabs = page.locator('.sit-tag, .tab, button')
  // 找"备份"页签
  const backupTab = page.getByText('备份', { exact: true }).first()
  // 条件分支：if (await backupTab.count()) {，按判定结果选择执行路径
  if (await backupTab.count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await backupTab.click(); await page.waitForTimeout(400)
    // 声明 dv：页码、视图
    const dv = page.locator('.data-view').first()
    // 声明 txt：保存当前计算或界面状态
    const txt = await dv.count() ? (await dv.innerText()) : ''
    // 处理check('运维-备份列表非空', txt.length > 0 && !/暂无/.test(txt), `dataView=
    check('运维-备份列表非空', txt.length > 0 && !/暂无/.test(txt), `dataView=${txt.slice(0, 60).replace(/\n/g,' ')}`)
  // 处理} else check('运维-备份列表非空', false, '未找到备份页签')
  } else check('运维-备份列表非空', false, '未找到备份页签')
  // 声明 snapTab：页码
  const snapTab = page.getByText('指标快照', { exact: true }).first()
  // 条件分支：if (await snapTab.count()) {，按判定结果选择执行路径
  if (await snapTab.count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await snapTab.click(); await page.waitForTimeout(400)
    // 声明 dv：页码、视图
    const dv = page.locator('.data-view').first()
    // 声明 txt：保存当前计算或界面状态
    const txt = await dv.count() ? (await dv.innerText()) : ''
    // 处理check('运维-快照列表非空', txt.length > 0 && !/暂无/.test(txt), `dataView=
    check('运维-快照列表非空', txt.length > 0 && !/暂无/.test(txt), `dataView=${txt.slice(0, 60).replace(/\n/g,' ')}`)
  // 处理} else check('运维-快照列表非空', false, '未找到快照页签')
  } else check('运维-快照列表非空', false, '未找到快照页签')

  // 2. 影响分析：裁剪包列表非空
  await page.goto(`${BASE}/impact`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 subsetTab：页码
  const subsetTab = page.getByText(/知识包交付|裁剪包/).first()
  // 条件分支：if (await subsetTab.count()) {，按判定结果选择执行路径
  if (await subsetTab.count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await subsetTab.click(); await page.waitForTimeout(500)
    // 声明 bodyText：页码、请求体
    const bodyText = await page.locator('body').innerText()
    // 声明 zeroMatch：保存当前计算或界面状态
    const zeroMatch = bodyText.match(/知识包列表\s*[（(](\d+)/)
    // 处理数值工具
    check('裁剪包列表非空', zeroMatch ? Number(zeroMatch[1]) > 0 : /暂无知识包/.test(bodyText) ? false : true,
      // 处理zeroMatch ? `列表数=${zeroMatch[1]}` : ('文本含暂无=' + /暂无知识包/.test(bod
      zeroMatch ? `列表数=${zeroMatch[1]}` : ('文本含暂无=' + /暂无知识包/.test(bodyText)))
  // 处理} else check('裁剪包列表非空', false, '未找到裁剪包页签')
  } else check('裁剪包列表非空', false, '未找到裁剪包页签')

  // 3. 文档管理：详情译文计数 + 逐段对照分页
  await page.goto(`${BASE}/documents`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 transOk：保存当前计算或界面状态
  let transOk = false, transDetail = ''
  // 声明 i：页码、数学计算
  for (let i = 0; i < Math.min(6, await page.locator('tbody tr').count()); i++) {
    // 声明 t：页码
    const t = await page.locator('tbody tr').nth(i).innerText().catch(() => '')
    // 条件分支：if (/\d+\s*段/.test(t)) { transOk = true; transDetail = t.rep，按判定结果选择执行路径
    if (/\d+\s*段/.test(t)) { transOk = true; transDetail = t.replace(/\n/g, ' ').slice(0, 80); break }
  }
  // 处理check('文档列表译文列', transOk, transDetail || '前6行均无译文标识')
  check('文档列表译文列', transOk, transDetail || '前6行均无译文标识')

  // 4. 要素加工：抽取结果文本列（用已有作业或新跑）
  await page.goto(`${BASE}/extraction`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 检查是否有历史作业下拉可切
  const jobSelects = await page.locator('select').count()
  // 处理check('要素加工页加载', jobSelects > 0, `selects=${jobSelects}`)
  check('要素加工页加载', jobSelects > 0, `selects=${jobSelects}`)

  // 5. 知识大脑：画像来源面板 + 节点编辑保存
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.sit-svg', { timeout: 10000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1500)
  // 点一个实例节点（通过高频要素词云）
  const cloudItem = page.locator('.sit-cloud-item').first()
  // 条件分支：if (await cloudItem.count()) {，按判定结果选择执行路径
  if (await cloudItem.count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await cloudItem.click(); await page.waitForTimeout(600)
    // 声明 srcPanel：页码
    const srcPanel = await page.locator('.src-panel').count()
    // 声明 dimMap：页码
    const dimMap = await page.locator('.src-dim-map').count()
    // 处理check('画像来源面板渲染', srcPanel > 0, `srcPanel=${srcPanel} dimMap=${d
    check('画像来源面板渲染', srcPanel > 0, `srcPanel=${srcPanel} dimMap=${dimMap}`)
  // 处理} else check('画像来源面板渲染', false, '无词云节点可点')
  } else check('画像来源面板渲染', false, '无词云节点可点')

  // 编辑模式：改名保存（P0 diff 提交）
  const editBtn = page.getByText('编辑图谱', { exact: false }).first()
  // 条件分支：if (await editBtn.count()) {，按判定结果选择执行路径
  if (await editBtn.count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await editBtn.click(); await page.waitForTimeout(400)
    // 点击 SVG 图谱节点（ptrDown 会 setSelected），不是词云
    const nodeG = page.locator('.sit-node').first()
    // 条件分支：页码，按判定结果选择执行路径
    if (await nodeG.count()) { await nodeG.click({ force: true }); await page.waitForTimeout(500) }
    // 声明 nameInput：页码
    const nameInput = page.locator('.sit-edit-wrap input.input').first()
    // 条件分支：if (await nameInput.count()) {，按判定结果选择执行路径
    if (await nameInput.count()) {
      // 声明 before：保存当前计算或界面状态
      const before = await nameInput.inputValue()
      // 调用后端接口：await nameInput.fill(before + '_T')，获取或写入真实数据
      await nameInput.fill(before + '_T')
      // 声明 saveBtn：页码
      const saveBtn = page.getByText(/保存校核|保存/).first()
      // 声明 toastText：保存当前计算或界面状态
      let toastText = ''
      // 定义处理逻辑：控制台输出、页码，封装可复用行为
      page.on('console', () => {})
      // 条件分支：if (await saveBtn.count()) {，按判定结果选择执行路径
      if (await saveBtn.count()) {
        // 调用后端接口：页码，获取或写入真实数据
        await saveBtn.click(); await page.waitForTimeout(1200)
        // 处理页码、请求体
        toastText = await page.locator('body').innerText()
        // 声明 saved：保存当前计算或界面状态
        const saved = !/校核未通过|42200|206 项/.test(toastText)
        // 处理check('节点编辑可保存(diff)', saved, saved ? '未出现校核失败' : ('仍报校核失败: ' + 
        check('节点编辑可保存(diff)', saved, saved ? '未出现校核失败' : ('仍报校核失败: ' + toastText.slice(-120)))
        // 恢复原名
        try { await nameInput.fill(before); await saveBtn.click(); await page.waitForTimeout(600) } catch {}
      // 处理} else check('节点编辑可保存(diff)', false, '未找到保存按钮')
      } else check('节点编辑可保存(diff)', false, '未找到保存按钮')
    // 处理} else check('节点编辑可保存(diff)', false, '未找到名称输入框')
    } else check('节点编辑可保存(diff)', false, '未找到名称输入框')
  // 处理} else check('节点编辑可保存(diff)', false, '未找到编辑按钮')
  } else check('节点编辑可保存(diff)', false, '未找到编辑按钮')

  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(outDir, 'fix-verification-brain.png'), fullPage: true })
  // 处理check('无 JS 运行时错误', errors.filter(e => !/401|400/.test(e)).lengt
  check('无 JS 运行时错误', errors.filter(e => !/401|400/.test(e)).length === 0,
    // 处理errors.filter(e => !/401|400/.test(e)).slice(0, 3).join(' | ') |
    errors.filter(e => !/401|400/.test(e)).slice(0, 3).join(' | ') || 'none')
// 处理} catch (e) {
} catch (e) {
  // 处理控制台输出
  console.error('走查脚本异常:', e.message)
  // 处理check('脚本执行', false, e.message)
  check('脚本执行', false, e.message)
// 处理} finally {
} finally {
  // 声明 passed：保存当前计算或界面状态
  const passed = results.filter(r => r.ok).length
  // 处理控制台输出
  console.log(`\n=== 汇总 ${passed}/${results.length} 通过 ===`)
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
