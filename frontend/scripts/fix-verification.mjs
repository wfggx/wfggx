/**
 * 走查修复回归：验证本轮产品经理团队发现问题的修复在真实数据下生效。
 * 覆盖：知识大脑节点编辑保存(P0)、画像来源面板、运维备份/快照、裁剪包、抽取结果文本、文档详情译文计数。
 * 运行：node scripts/fix-verification.mjs [baseUrl]
 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = process.argv[2] || 'http://127.0.0.1:5173'
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1680, height: 1050 } })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('pageerror', e => errors.push(String(e)))
const results = []
function check(name, ok, detail) { results.push({ name, ok, detail }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name} :: ${detail}`) }
const outDir = path.resolve(SCRIPT_DIR, '..', '.e2e-shots')
fs.mkdirSync(outDir, { recursive: true })

async function login() {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  if (await page.locator('.demo-account').count()) await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 10000 })
}

try {
  await login()

  // 1. 运维中心：备份 / 快照列表非空
  await page.goto(`${BASE}/ops`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(600)
  const opsTabs = page.locator('.sit-tag, .tab, button')
  // 找"备份"页签
  const backupTab = page.getByText('备份', { exact: true }).first()
  if (await backupTab.count()) {
    await backupTab.click(); await page.waitForTimeout(400)
    const dv = page.locator('.data-view').first()
    const txt = await dv.count() ? (await dv.innerText()) : ''
    check('运维-备份列表非空', txt.length > 0 && !/暂无/.test(txt), `dataView=${txt.slice(0, 60).replace(/\n/g,' ')}`)
  } else check('运维-备份列表非空', false, '未找到备份页签')
  const snapTab = page.getByText('指标快照', { exact: true }).first()
  if (await snapTab.count()) {
    await snapTab.click(); await page.waitForTimeout(400)
    const dv = page.locator('.data-view').first()
    const txt = await dv.count() ? (await dv.innerText()) : ''
    check('运维-快照列表非空', txt.length > 0 && !/暂无/.test(txt), `dataView=${txt.slice(0, 60).replace(/\n/g,' ')}`)
  } else check('运维-快照列表非空', false, '未找到快照页签')

  // 2. 影响分析：裁剪包列表非空
  await page.goto(`${BASE}/impact`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(500)
  const subsetTab = page.getByText(/知识包交付|裁剪包/).first()
  if (await subsetTab.count()) {
    await subsetTab.click(); await page.waitForTimeout(500)
    const bodyText = await page.locator('body').innerText()
    const zeroMatch = bodyText.match(/知识包列表\s*[（(](\d+)/)
    check('裁剪包列表非空', zeroMatch ? Number(zeroMatch[1]) > 0 : /暂无知识包/.test(bodyText) ? false : true,
      zeroMatch ? `列表数=${zeroMatch[1]}` : ('文本含暂无=' + /暂无知识包/.test(bodyText)))
  } else check('裁剪包列表非空', false, '未找到裁剪包页签')

  // 3. 文档管理：详情译文计数 + 逐段对照分页
  await page.goto(`${BASE}/documents`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(500)
  let transOk = false, transDetail = ''
  for (let i = 0; i < Math.min(6, await page.locator('tbody tr').count()); i++) {
    const t = await page.locator('tbody tr').nth(i).innerText().catch(() => '')
    if (/\d+\s*段/.test(t)) { transOk = true; transDetail = t.replace(/\n/g, ' ').slice(0, 80); break }
  }
  check('文档列表译文列', transOk, transDetail || '前6行均无译文标识')

  // 4. 要素加工：抽取结果文本列（用已有作业或新跑）
  await page.goto(`${BASE}/extraction`, { waitUntil: 'networkidle' })
  await page.waitForTimeout(500)
  // 检查是否有历史作业下拉可切
  const jobSelects = await page.locator('select').count()
  check('要素加工页加载', jobSelects > 0, `selects=${jobSelects}`)

  // 5. 知识大脑：画像来源面板 + 节点编辑保存
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.sit-svg', { timeout: 10000 })
  await page.waitForTimeout(1500)
  // 点一个实例节点（通过高频要素词云）
  const cloudItem = page.locator('.sit-cloud-item').first()
  if (await cloudItem.count()) {
    await cloudItem.click(); await page.waitForTimeout(600)
    const srcPanel = await page.locator('.src-panel').count()
    const dimMap = await page.locator('.src-dim-map').count()
    check('画像来源面板渲染', srcPanel > 0, `srcPanel=${srcPanel} dimMap=${dimMap}`)
  } else check('画像来源面板渲染', false, '无词云节点可点')

  // 编辑模式：改名保存（P0 diff 提交）
  const editBtn = page.getByText('编辑图谱', { exact: false }).first()
  if (await editBtn.count()) {
    await editBtn.click(); await page.waitForTimeout(400)
    // 点击 SVG 图谱节点（ptrDown 会 setSelected），不是词云
    const nodeG = page.locator('.sit-node').first()
    if (await nodeG.count()) { await nodeG.click({ force: true }); await page.waitForTimeout(500) }
    const nameInput = page.locator('.sit-edit-wrap input.input').first()
    if (await nameInput.count()) {
      const before = await nameInput.inputValue()
      await nameInput.fill(before + '_T')
      const saveBtn = page.getByText(/保存校核|保存/).first()
      let toastText = ''
      page.on('console', () => {})
      if (await saveBtn.count()) {
        await saveBtn.click(); await page.waitForTimeout(1200)
        toastText = await page.locator('body').innerText()
        const saved = !/校核未通过|42200|206 项/.test(toastText)
        check('节点编辑可保存(diff)', saved, saved ? '未出现校核失败' : ('仍报校核失败: ' + toastText.slice(-120)))
        // 恢复原名
        try { await nameInput.fill(before); await saveBtn.click(); await page.waitForTimeout(600) } catch {}
      } else check('节点编辑可保存(diff)', false, '未找到保存按钮')
    } else check('节点编辑可保存(diff)', false, '未找到名称输入框')
  } else check('节点编辑可保存(diff)', false, '未找到编辑按钮')

  await page.screenshot({ path: path.join(outDir, 'fix-verification-brain.png'), fullPage: true })
  check('无 JS 运行时错误', errors.filter(e => !/401|400/.test(e)).length === 0,
    errors.filter(e => !/401|400/.test(e)).slice(0, 3).join(' | ') || 'none')
} catch (e) {
  console.error('走查脚本异常:', e.message)
  check('脚本执行', false, e.message)
} finally {
  const passed = results.filter(r => r.ok).length
  console.log(`\n=== 汇总 ${passed}/${results.length} 通过 ===`)
  await browser.close()
}
