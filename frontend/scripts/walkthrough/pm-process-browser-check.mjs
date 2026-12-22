/**
 * 知识加工线走查：浏览器真实操作（文档管理 / 要素加工 / 术语对齐）。
 * 运行：node scripts/walkthrough/pm-process-browser-check.mjs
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
// 声明 SHOTS：保存当前计算或界面状态
const SHOTS = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-process')
// 声明 OUT：保存当前计算或界面状态
const OUT = path.join(SCRIPT_DIR, 'pm-browser-results.json')
// 处理fs.mkdirSync(SHOTS, { recursive: true })
fs.mkdirSync(SHOTS, { recursive: true })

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
// 声明 records：保存当前计算或界面状态
const records = []
// 声明 consoleErrors：保存当前计算或界面状态
const consoleErrors = []
// 声明 pageErrors：保存当前计算或界面状态
const pageErrors = []
// 声明 apiFailures：保存当前计算或界面状态
const apiFailures = []

// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') consoleErrors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => pageErrors.push(String(e)))
// 定义处理逻辑：响应、页码，封装可复用行为
page.on('response', r => {
  // 声明 u：保存当前计算或界面状态
  const u = r.url()
  // 条件分支：状态、后端接口客户端，按判定结果选择执行路径
  if (u.includes('/api/v1/') && r.status() >= 400) {
    // 处理状态
    apiFailures.push({ status: r.status(), url: u.replace(BASE, '') })
  }
})

// 定义处理逻辑：函数要素，封装可复用行为
function log(tag, obj) {
  // 声明 rec：保存当前计算或界面状态
  const rec = { tag, ...obj }
  // 处理records.push(rec)
  records.push(rec)
  // 处理控制台输出、JSON 编解码
  console.log(tag, JSON.stringify(obj))
}
// 定义处理逻辑：函数要素、名称，封装可复用行为
async function shot(name) {
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.screenshot({ path: path.join(SHOTS, name), fullPage: true })
}
// 定义处理逻辑：函数要素，封装可复用行为
async function toastText() {
  // 声明 t：轻提示、页码
  const t = page.locator('.toast')
  // 条件分支：if (await t.count()) return (await t.first().textContent())?，按判定结果选择执行路径
  if (await t.count()) return (await t.first().textContent())?.trim() || ''
  // 返回return ''，交付给调用方或渲染层
  return ''
}

// 异常保护：try {，避免界面崩溃
try {
  // ---------- 登录 ----------
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(url => !url.pathname.includes('/login'))
  // 处理页码
  log('LOGIN', { url: page.url() })

  // ---------- 文档管理 ----------
  await page.goto(`${BASE}/documents`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('table.data-table tbody tr')
  // 声明 docRows：页码
  const docRows = await page.locator('table.data-table tbody tr').count()
  // 声明 docHeaders：页码
  const docHeaders = await page.locator('table.data-table thead th').allTextContents()
  // 声明 docPager：页码
  const docPager = await page.locator('.pager').first().textContent()
  // 声明 transBadges：页码
  const transBadges = await page.locator('td .badge-ok').allTextContents()
  // 处理log('DOC_LIST', { docRows, docHeaders, docPager: docPager?.trim(
  log('DOC_LIST', { docRows, docHeaders, docPager: docPager?.trim(), transBadges })
  // 调用后端接口：await shot('01-documents-list.png')，获取或写入真实数据
  await shot('01-documents-list.png')

  // 上传：空文件 + 不支持格式，均不应写库
  await page.getByRole('button', { name: '导入', exact: true }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(300)
  // 处理轻提示
  log('UPLOAD_EMPTY', { toast: await toastText() })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('input[type=file]').setInputFiles({
    // 处理名称
    name: 'walkthrough.md', mimeType: 'text/markdown', buffer: Buffer.from('# test\n'),
  })
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '导入', exact: true }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理轻提示
  log('UPLOAD_BAD_EXT', { toast: await toastText() })
  // 调用后端接口：await shot('02-documents-upload-error.png')，获取或写入真实数据
  await shot('02-documents-upload-error.png')

  // 打开文档 1（真实数据含 300 段译文）
  const doc1Row = page.locator('table.data-table tbody tr').filter({ hasText: 'ADRP 1-03' }).first()
  // 调用后端接口：await doc1Row.locator('a').first().click()，获取或写入真实数据
  await doc1Row.locator('a').first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 detail：页码
  const detail = page.locator('.card').last()

  // 段落浏览：检查是否仅首屏 + 是否有分页控件
  const paraTexts = await detail.locator('div.spread.text-sm').allTextContents()
  // 声明 paraPagerCount：保存当前计算或界面状态
  const paraPagerCount = await detail.locator('.pager').count()
  // 处理log('DOC_PARAGRAPHS', {
  log('DOC_PARAGRAPHS', {
    // 处理rendered: paraTexts.length,
    rendered: paraTexts.length,
    // 处理first: paraTexts[0]?.slice(0, 80),
    first: paraTexts[0]?.slice(0, 80),
    // 处理last: paraTexts.at(-1)?.slice(0, 80),
    last: paraTexts.at(-1)?.slice(0, 80),
    // 处理pagerCount: paraPagerCount,
    pagerCount: paraPagerCount,
  })
  // 调用后端接口：await shot('03-documents-paragraphs.png')，获取或写入真实数据
  await shot('03-documents-paragraphs.png')

  // 管理属性：保存当前标题（同值，不改动业务数据）
  await detail.getByRole('button', { name: /管理属性/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 attrInputs：保存当前计算或界面状态
  const attrInputs = await detail.locator('input.input').count()
  // 声明 titleValue：标题
  const titleValue = await detail.locator('#attr-title').inputValue()
  // 调用后端接口：名称，获取或写入真实数据
  await detail.getByRole('button', { name: '保存' }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 处理轻提示
  log('DOC_ATTRIBUTES', { attrInputs, titleValue, toast: await toastText() })
  // 调用后端接口：await shot('04-documents-attributes.png')，获取或写入真实数据
  await shot('04-documents-attributes.png')

  // 译文管理：首条 draft 保存并批准（真实写回）
  await detail.getByRole('button', { name: /译文管理/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 transRowsBefore：保存当前计算或界面状态
  const transRowsBefore = await detail.locator('textarea.textarea').count()
  // 声明 transCountText：标题
  const transCountText = await detail.locator('.card-title').first().textContent()
  // 声明 approveBtns：名称
  const approveBtns = detail.getByRole('button', { name: /保存并批准/ })
  // 声明 enabledApprove：保存当前计算或界面状态
  let enabledApprove = 0
  // 声明 i：保存当前计算或界面状态
  for (let i = 0; i < await approveBtns.count(); i++) {
    // 条件分支：if (await approveBtns.nth(i).isEnabled()) enabledApprove++，按判定结果选择执行路径
    if (await approveBtns.nth(i).isEnabled()) enabledApprove++
  }
  // 条件分支：if (enabledApprove > 0) {，按判定结果选择执行路径
  if (enabledApprove > 0) {
    // 声明 i：保存当前计算或界面状态
    for (let i = 0; i < await approveBtns.count(); i++) {
      // 条件分支：if (await approveBtns.nth(i).isEnabled()) { await approveBtn，按判定结果选择执行路径
      if (await approveBtns.nth(i).isEnabled()) { await approveBtns.nth(i).click(); break }
    }
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(700)
  }
  // 处理log('DOC_TRANSLATIONS', {
  log('DOC_TRANSLATIONS', {
    // 处理rendered: transRowsBefore,
    rendered: transRowsBefore,
    // 处理approveEnabled: enabledApprove,
    approveEnabled: enabledApprove,
    // 处理轻提示
    toast: await toastText(),
    // 处理标题
    title: transCountText?.trim(),
  })
  // 调用后端接口：await shot('05-documents-translations.png')，获取或写入真实数据
  await shot('05-documents-translations.png')

  // 逐段对照：原文骨架与译文对齐
  await detail.getByRole('button', { name: /逐段对照/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 cmpRows：保存当前计算或界面状态
  const cmpRows = await detail.locator('.cmp-row').count()
  // 声明 cmpSrc：保存当前计算或界面状态
  const cmpSrc = await detail.locator('.cmp-row .cmp-src .cmp-text').first().textContent()
  // 声明 cmpTgt：保存当前计算或界面状态
  const cmpTgt = await detail.locator('.cmp-row .cmp-tgt textarea').first().inputValue().catch(() => null)
  // 声明 cmpPagerCount：保存当前计算或界面状态
  const cmpPagerCount = await detail.locator('.pager').count()
  // 处理log('DOC_COMPARE', {
  log('DOC_COMPARE', {
    // 处理rendered: cmpRows,
    rendered: cmpRows,
    // 处理firstSrc: cmpSrc?.slice(0, 70),
    firstSrc: cmpSrc?.slice(0, 70),
    // 处理firstTgt: (cmpTgt || '').slice(0, 70),
    firstTgt: (cmpTgt || '').slice(0, 70),
    // 处理pagerCount: cmpPagerCount,
    pagerCount: cmpPagerCount,
  })
  // 调用后端接口：await shot('06-documents-compare.png')，获取或写入真实数据
  await shot('06-documents-compare.png')

  // 文档关系：空状态 + 未选目标时的错误提示
  await detail.getByRole('button', { name: /文档关系/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 relEmpty：保存当前计算或界面状态
  const relEmpty = await detail.locator('.empty').textContent().catch(() => '')
  // 声明 relTargetOptions：保存当前计算或界面状态
  const relTargetOptions = await detail.locator('select.select').first().locator('option').count()
  // 调用后端接口：名称，获取或写入真实数据
  await detail.getByRole('button', { name: '新增关系' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(300)
  // 处理轻提示
  log('DOC_RELATIONS', { emptyText: relEmpty?.trim(), targetOptions: relTargetOptions, toast: await toastText() })
  // 调用后端接口：await shot('07-documents-relations.png')，获取或写入真实数据
  await shot('07-documents-relations.png')

  // 删除影响评估：只看弹窗，不确认删除
  await doc1Row.locator('button.btn-danger').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.modal')
  // 声明 impactText：页码
  const impactText = await page.locator('.modal').textContent()
  // 声明 confirmDisabled：名称、页码
  const confirmDisabled = await page.getByRole('button', { name: '确认删除' }).isDisabled()
  // 处理log('DOC_DELETE_IMPACT', { impactText: impactText?.replace(/\s+/
  log('DOC_DELETE_IMPACT', { impactText: impactText?.replace(/\s+/g, ' ').trim(), confirmDisabled })
  // 调用后端接口：影响分析，获取或写入真实数据
  await shot('08-documents-delete-impact.png')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '取消' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(200)

  // ---------- 要素加工 ----------
  await page.goto(`${BASE}/extraction`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('select.select')
  // 声明 docSelect：页码
  const docSelect = page.locator('select.select').first()
  // 调用后端接口：中文字段标签映射，获取或写入真实数据
  await docSelect.selectOption({ label: 'ADRP 1-03 陆军通用任务清单（Chapter 1 机动与机动战）' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(300)
  // 处理log('EXTRACTION_READY', { selected: await docSelect.inputValue()
  log('EXTRACTION_READY', { selected: await docSelect.inputValue() })

  // 声明 t0：日期时间
  const t0 = Date.now()
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /启动抽取/ }).click()
  // 声明 progressSeen：保存当前计算或界面状态
  let progressSeen = []
  // 声明 resultRows：保存当前计算或界面状态
  let resultRows = 0
  // 声明 resultTitle：保存当前计算或界面状态
  let resultTitle = ''
  // 声明 failedText：保存当前计算或界面状态
  let failedText = ''
  // 声明 i：保存当前计算或界面状态
  for (let i = 0; i < 240; i++) {
    // 声明 stateBox：页码
    const stateBox = await page.locator('.state-box').count()
    // 条件分支：if (stateBox) {，按判定结果选择执行路径
    if (stateBox) {
      // 声明 txt：页码
      const txt = (await page.locator('.state-box').first().textContent())?.replace(/\s+/g, ' ').trim()
      // 条件分支：if (txt && progressSeen.at(-1) !== txt) progressSeen.push(tx，按判定结果选择执行路径
      if (txt && progressSeen.at(-1) !== txt) progressSeen.push(txt)
    }
    // 声明 rows：页码
    const rows = await page.locator('table.data-table tbody tr').count()
    // 条件分支：if (rows > 0) {，按判定结果选择执行路径
    if (rows > 0) {
      // 处理resultRows = rows
      resultRows = rows
      // 处理标题、页码
      resultTitle = (await page.locator('.card-title').filter({ hasText: '抽取结果' }).first().textContent())?.trim() || ''
      // 处理break
      break
    }
    // 声明 errBox：页码
    const errBox = await page.locator('.error-box').count()
    // 条件分支：if (errBox) {，按判定结果选择执行路径
    if (errBox) {
      // 处理页码
      failedText = (await page.locator('.error-box').first().textContent())?.trim() || ''
      // 处理break
      break
    }
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(500)
  }
  // 声明 elapsed：日期时间
  const elapsed = Date.now() - t0
  // 处理log('EXTRACTION_RUN', {
  log('EXTRACTION_RUN', {
    // 处理elapsedMs: elapsed,
    elapsedMs: elapsed,
    // 处理progressSeen,
    progressSeen,
    // 处理resultRows,
    resultRows,
    // 处理resultTitle,
    resultTitle,
    // 处理failedText,
    failedText,
    // 处理轻提示
    toast: await toastText(),
  })
  // 调用后端接口：要素抽取，获取或写入真实数据
  await shot('09-extraction-results.png')

  // 转换入口：勾选一条后按钮应为可用；不实际执行批量写库
  if (resultRows > 0) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.locator('table.data-table tbody tr').first().locator('input[type=checkbox]').check()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(200)
  }
  // 声明 toTermsButtons：页码
  const toTermsButtons = await page.locator('button').filter({ hasText: /进术语/ }).allTextContents()
  // 遍历处理：log('EXTRACTION_TO_TERMS_ENTRY', { buttons: toTermsButtons.m，逐项生成或校验结果
  log('EXTRACTION_TO_TERMS_ENTRY', { buttons: toTermsButtons.map(s => s.trim()) })

  // 术语定向抽取：选 2 个术语跑出候选，不点击“保存进知识实例”
  await page.getByRole('button', { name: /术语定向抽取/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 termButtons：页码
  const termButtons = page.locator('.card').filter({ hasText: '参与抽取的术语' }).locator('button.btn-sm')
  // 声明 termBtnCount：保存当前计算或界面状态
  const termBtnCount = await termButtons.count()
  // 声明 i：数学计算
  for (let i = 0; i < Math.min(2, termBtnCount); i++) await termButtons.nth(i).click()
  // 声明 pickedTerms：保存当前计算或界面状态
  const pickedTerms = []
  // 声明 i：数学计算
  for (let i = 0; i < Math.min(2, termBtnCount); i++) pickedTerms.push((await termButtons.nth(i).textContent())?.trim())
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /术语抽取/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(2500)
  // 声明 termRows：页码
  const termRows = await page.locator('table.data-table tbody tr').count()
  // 声明 termEmpty：页码
  const termEmpty = await page.locator('.empty').allTextContents()
  // 声明 saveInstancesDisabled：名称、页码
  const saveInstancesDisabled = await page.getByRole('button', { name: /全部保存进知识实例/ }).isDisabled()
  // 处理log('EXTRACTION_TERM_RUN', {
  log('EXTRACTION_TERM_RUN', {
    // 处理termButtonCount: termBtnCount,
    termButtonCount: termBtnCount,
    // 处理pickedTerms,
    pickedTerms,
    // 处理termRows,
    termRows,
    // 遍历处理：emptyTexts: termEmpty.map(s => s.trim()),，逐项生成或校验结果
    emptyTexts: termEmpty.map(s => s.trim()),
    // 处理saveInstancesDisabled,
    saveInstancesDisabled,
    // 处理轻提示
    toast: await toastText(),
  })
  // 调用后端接口：要素抽取、运行术语库，获取或写入真实数据
  await shot('10-extraction-term-candidates.png')

  // ---------- 术语对齐 ----------
  await page.goto(`${BASE}/alignment`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('select.select')
  // 声明 alignDocSelect：页码
  const alignDocSelect = page.locator('select.select').first()
  // 调用后端接口：中文字段标签映射，获取或写入真实数据
  await alignDocSelect.selectOption({ label: 'ADRP 1-03 陆军通用任务清单（Chapter 1 机动与机动战）' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 alignRows：页码
  const alignRows = await page.locator('tbody tr').count()
  // 声明 alignTotalText：页码
  const alignTotalText = await page.locator('.text-sm.text-muted').filter({ hasText: '共 ' }).first().textContent()
  // 声明 alignPager：页码
  const alignPager = await page.locator('.pager').first().textContent()
  // 声明 firstRow：页码
  const firstRow = await page.locator('tbody tr').first().textContent()
  // 处理log('ALIGN_LIST', {
  log('ALIGN_LIST', {
    // 处理renderedRows: alignRows,
    renderedRows: alignRows,
    // 处理totalText: alignTotalText?.trim(),
    totalText: alignTotalText?.trim(),
    // 处理pager: alignPager?.trim(),
    pager: alignPager?.trim(),
    // 处理firstRow: firstRow?.replace(/\s+/g, ' ').trim().slice(0, 180),
    firstRow: firstRow?.replace(/\s+/g, ' ').trim().slice(0, 180),
  })
  // 调用后端接口：术语对齐，获取或写入真实数据
  await shot('11-alignment-list.png')

  // 分页：下一页首行序号应为 21
  await page.locator('.pager').getByRole('button', { name: '下一页' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 page2First：页码
  const page2First = await page.locator('tbody tr').first().locator('td').first().textContent()
  // 处理log('ALIGN_PAGINATION', { page2FirstIndex: page2First?.trim() })
  log('ALIGN_PAGINATION', { page2FirstIndex: page2First?.trim() })
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.locator('.pager').getByRole('button', { name: '上一页' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)

  // 筛选分类 new
  const matchSelect = page.locator('select.select').nth(1)
  // 调用后端接口：await matchSelect.selectOption('new')，获取或写入真实数据
  await matchSelect.selectOption('new')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 filteredTotal：页码
  const filteredTotal = await page.locator('.text-sm.text-muted').filter({ hasText: '共 ' }).first().textContent()
  // 处理log('ALIGN_FILTER', { matchType: 'new', totalText: filteredTotal
  log('ALIGN_FILTER', { matchType: 'new', totalText: filteredTotal?.trim() })
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '清除筛选' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)

  // 重新分析：幂等，不应新增候选
  const beforeAnalyze = await page.locator('.text-sm.text-muted').filter({ hasText: '共 ' }).first().textContent()
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /分析对齐/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1200)
  // 声明 afterAnalyze：页码
  const afterAnalyze = await page.locator('.text-sm.text-muted').filter({ hasText: '共 ' }).first().textContent()
  // 处理轻提示
  log('ALIGN_ANALYZE', { before: beforeAnalyze?.trim(), after: afterAnalyze?.trim(), toast: await toastText() })

  // 人工决策：采纳第一条（真实写回），检查合并按钮是否存在
  const mergeButtons = await page.locator('button').filter({ hasText: /合并/ }).count()
  // 声明 firstApprove：名称、页码
  const firstApprove = page.locator('tbody tr').first().getByRole('button', { name: '采纳' })
  // 调用后端接口：await firstApprove.click()，获取或写入真实数据
  await firstApprove.click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 firstDecision：页码
  const firstDecision = await page.locator('tbody tr').first().locator('td').nth(6).textContent()
  // 处理log('ALIGN_DECISION', {
  log('ALIGN_DECISION', {
    // 处理mergeButtonCount: mergeButtons,
    mergeButtonCount: mergeButtons,
    // 处理decisionBadge: firstDecision?.trim(),
    decisionBadge: firstDecision?.trim(),
    // 处理轻提示
    toast: await toastText(),
  })
  // 调用后端接口：术语对齐，获取或写入真实数据
  await shot('12-alignment-decision.png')
// 处理} catch (e) {
} catch (e) {
  // 处理字符串工具
  log('FATAL', { error: String(e) })
  // 调用后端接口：await shot('99-fatal.png')，获取或写入真实数据
  await shot('99-fatal.png')
// 处理} finally {
} finally {
  // 处理records.push({ tag: 'CONSOLE_ERRORS', errors: consoleErrors.slic
  records.push({ tag: 'CONSOLE_ERRORS', errors: consoleErrors.slice(0, 30) })
  // 处理records.push({ tag: 'PAGE_ERRORS', errors: pageErrors.slice(0, 3
  records.push({ tag: 'PAGE_ERRORS', errors: pageErrors.slice(0, 30) })
  // 处理records.push({ tag: 'API_FAILURES', failures: apiFailures.slice(
  records.push({ tag: 'API_FAILURES', failures: apiFailures.slice(0, 50) })
  // 处理JSON 编解码
  fs.writeFileSync(OUT, JSON.stringify(records, null, 2), 'utf-8')
  // 处理控制台输出
  console.log('OUTPUT', OUT)
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
}
