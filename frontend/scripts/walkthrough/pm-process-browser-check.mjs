/**
 * 知识加工线走查：浏览器真实操作（文档管理 / 要素加工 / 术语对齐）。
 * 运行：node scripts/walkthrough/pm-process-browser-check.mjs
 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = 'http://127.0.0.1:5173'
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const SHOTS = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-process')
const OUT = path.join(SCRIPT_DIR, 'pm-browser-results.json')
fs.mkdirSync(SHOTS, { recursive: true })

const launchOpts = { headless: true }
if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
const browser = await chromium.launch(launchOpts)
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
const page = await ctx.newPage()
const records = []
const consoleErrors = []
const pageErrors = []
const apiFailures = []

page.on('console', m => { if (m.type() === 'error') consoleErrors.push(m.text()) })
page.on('pageerror', e => pageErrors.push(String(e)))
page.on('response', r => {
  const u = r.url()
  if (u.includes('/api/v1/') && r.status() >= 400) {
    apiFailures.push({ status: r.status(), url: u.replace(BASE, '') })
  }
})

function log(tag, obj) {
  const rec = { tag, ...obj }
  records.push(rec)
  console.log(tag, JSON.stringify(obj))
}
async function shot(name) {
  await page.screenshot({ path: path.join(SHOTS, name), fullPage: true })
}
async function toastText() {
  const t = page.locator('.toast')
  if (await t.count()) return (await t.first().textContent())?.trim() || ''
  return ''
}

try {
  // ---------- 登录 ----------
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'))
  log('LOGIN', { url: page.url() })

  // ---------- 文档管理 ----------
  await page.goto(`${BASE}/documents`, { waitUntil: 'networkidle' })
  await page.waitForSelector('table.data-table tbody tr')
  const docRows = await page.locator('table.data-table tbody tr').count()
  const docHeaders = await page.locator('table.data-table thead th').allTextContents()
  const docPager = await page.locator('.pager').first().textContent()
  const transBadges = await page.locator('td .badge-ok').allTextContents()
  log('DOC_LIST', { docRows, docHeaders, docPager: docPager?.trim(), transBadges })
  await shot('01-documents-list.png')

  // 上传：空文件 + 不支持格式，均不应写库
  await page.getByRole('button', { name: '导入', exact: true }).click()
  await page.waitForTimeout(300)
  log('UPLOAD_EMPTY', { toast: await toastText() })
  await page.locator('input[type=file]').setInputFiles({
    name: 'walkthrough.md', mimeType: 'text/markdown', buffer: Buffer.from('# test\n'),
  })
  await page.getByRole('button', { name: '导入', exact: true }).click()
  await page.waitForTimeout(600)
  log('UPLOAD_BAD_EXT', { toast: await toastText() })
  await shot('02-documents-upload-error.png')

  // 打开文档 1（真实数据含 300 段译文）
  const doc1Row = page.locator('table.data-table tbody tr').filter({ hasText: 'ADRP 1-03' }).first()
  await doc1Row.locator('a').first().click()
  await page.waitForTimeout(700)
  const detail = page.locator('.card').last()

  // 段落浏览：检查是否仅首屏 + 是否有分页控件
  const paraTexts = await detail.locator('div.spread.text-sm').allTextContents()
  const paraPagerCount = await detail.locator('.pager').count()
  log('DOC_PARAGRAPHS', {
    rendered: paraTexts.length,
    first: paraTexts[0]?.slice(0, 80),
    last: paraTexts.at(-1)?.slice(0, 80),
    pagerCount: paraPagerCount,
  })
  await shot('03-documents-paragraphs.png')

  // 管理属性：保存当前标题（同值，不改动业务数据）
  await detail.getByRole('button', { name: /管理属性/ }).click()
  await page.waitForTimeout(500)
  const attrInputs = await detail.locator('input.input').count()
  const titleValue = await detail.locator('#attr-title').inputValue()
  await detail.getByRole('button', { name: '保存' }).first().click()
  await page.waitForTimeout(500)
  log('DOC_ATTRIBUTES', { attrInputs, titleValue, toast: await toastText() })
  await shot('04-documents-attributes.png')

  // 译文管理：首条 draft 保存并批准（真实写回）
  await detail.getByRole('button', { name: /译文管理/ }).click()
  await page.waitForTimeout(600)
  const transRowsBefore = await detail.locator('textarea.textarea').count()
  const transCountText = await detail.locator('.card-title').first().textContent()
  const approveBtns = detail.getByRole('button', { name: /保存并批准/ })
  let enabledApprove = 0
  for (let i = 0; i < await approveBtns.count(); i++) {
    if (await approveBtns.nth(i).isEnabled()) enabledApprove++
  }
  if (enabledApprove > 0) {
    for (let i = 0; i < await approveBtns.count(); i++) {
      if (await approveBtns.nth(i).isEnabled()) { await approveBtns.nth(i).click(); break }
    }
    await page.waitForTimeout(700)
  }
  log('DOC_TRANSLATIONS', {
    rendered: transRowsBefore,
    approveEnabled: enabledApprove,
    toast: await toastText(),
    title: transCountText?.trim(),
  })
  await shot('05-documents-translations.png')

  // 逐段对照：原文骨架与译文对齐
  await detail.getByRole('button', { name: /逐段对照/ }).click()
  await page.waitForTimeout(600)
  const cmpRows = await detail.locator('.cmp-row').count()
  const cmpSrc = await detail.locator('.cmp-row .cmp-src .cmp-text').first().textContent()
  const cmpTgt = await detail.locator('.cmp-row .cmp-tgt textarea').first().inputValue().catch(() => null)
  const cmpPagerCount = await detail.locator('.pager').count()
  log('DOC_COMPARE', {
    rendered: cmpRows,
    firstSrc: cmpSrc?.slice(0, 70),
    firstTgt: (cmpTgt || '').slice(0, 70),
    pagerCount: cmpPagerCount,
  })
  await shot('06-documents-compare.png')

  // 文档关系：空状态 + 未选目标时的错误提示
  await detail.getByRole('button', { name: /文档关系/ }).click()
  await page.waitForTimeout(500)
  const relEmpty = await detail.locator('.empty').textContent().catch(() => '')
  const relTargetOptions = await detail.locator('select.select').first().locator('option').count()
  await detail.getByRole('button', { name: '新增关系' }).click()
  await page.waitForTimeout(300)
  log('DOC_RELATIONS', { emptyText: relEmpty?.trim(), targetOptions: relTargetOptions, toast: await toastText() })
  await shot('07-documents-relations.png')

  // 删除影响评估：只看弹窗，不确认删除
  await doc1Row.locator('button.btn-danger').click()
  await page.waitForSelector('.modal')
  const impactText = await page.locator('.modal').textContent()
  const confirmDisabled = await page.getByRole('button', { name: '确认删除' }).isDisabled()
  log('DOC_DELETE_IMPACT', { impactText: impactText?.replace(/\s+/g, ' ').trim(), confirmDisabled })
  await shot('08-documents-delete-impact.png')
  await page.getByRole('button', { name: '取消' }).click()
  await page.waitForTimeout(200)

  // ---------- 要素加工 ----------
  await page.goto(`${BASE}/extraction`, { waitUntil: 'networkidle' })
  await page.waitForSelector('select.select')
  const docSelect = page.locator('select.select').first()
  await docSelect.selectOption({ label: 'ADRP 1-03 陆军通用任务清单（Chapter 1 机动与机动战）' })
  await page.waitForTimeout(300)
  log('EXTRACTION_READY', { selected: await docSelect.inputValue() })

  const t0 = Date.now()
  await page.getByRole('button', { name: /启动抽取/ }).click()
  let progressSeen = []
  let resultRows = 0
  let resultTitle = ''
  let failedText = ''
  for (let i = 0; i < 240; i++) {
    const stateBox = await page.locator('.state-box').count()
    if (stateBox) {
      const txt = (await page.locator('.state-box').first().textContent())?.replace(/\s+/g, ' ').trim()
      if (txt && progressSeen.at(-1) !== txt) progressSeen.push(txt)
    }
    const rows = await page.locator('table.data-table tbody tr').count()
    if (rows > 0) {
      resultRows = rows
      resultTitle = (await page.locator('.card-title').filter({ hasText: '抽取结果' }).first().textContent())?.trim() || ''
      break
    }
    const errBox = await page.locator('.error-box').count()
    if (errBox) {
      failedText = (await page.locator('.error-box').first().textContent())?.trim() || ''
      break
    }
    await page.waitForTimeout(500)
  }
  const elapsed = Date.now() - t0
  log('EXTRACTION_RUN', {
    elapsedMs: elapsed,
    progressSeen,
    resultRows,
    resultTitle,
    failedText,
    toast: await toastText(),
  })
  await shot('09-extraction-results.png')

  // 转换入口：勾选一条后按钮应为可用；不实际执行批量写库
  if (resultRows > 0) {
    await page.locator('table.data-table tbody tr').first().locator('input[type=checkbox]').check()
    await page.waitForTimeout(200)
  }
  const toTermsButtons = await page.locator('button').filter({ hasText: /进术语/ }).allTextContents()
  log('EXTRACTION_TO_TERMS_ENTRY', { buttons: toTermsButtons.map(s => s.trim()) })

  // 术语定向抽取：选 2 个术语跑出候选，不点击“保存进知识实例”
  await page.getByRole('button', { name: /术语定向抽取/ }).click()
  await page.waitForTimeout(500)
  const termButtons = page.locator('.card').filter({ hasText: '参与抽取的术语' }).locator('button.btn-sm')
  const termBtnCount = await termButtons.count()
  for (let i = 0; i < Math.min(2, termBtnCount); i++) await termButtons.nth(i).click()
  const pickedTerms = []
  for (let i = 0; i < Math.min(2, termBtnCount); i++) pickedTerms.push((await termButtons.nth(i).textContent())?.trim())
  await page.getByRole('button', { name: /术语抽取/ }).click()
  await page.waitForTimeout(2500)
  const termRows = await page.locator('table.data-table tbody tr').count()
  const termEmpty = await page.locator('.empty').allTextContents()
  const saveInstancesDisabled = await page.getByRole('button', { name: /全部保存进知识实例/ }).isDisabled()
  log('EXTRACTION_TERM_RUN', {
    termButtonCount: termBtnCount,
    pickedTerms,
    termRows,
    emptyTexts: termEmpty.map(s => s.trim()),
    saveInstancesDisabled,
    toast: await toastText(),
  })
  await shot('10-extraction-term-candidates.png')

  // ---------- 术语对齐 ----------
  await page.goto(`${BASE}/alignment`, { waitUntil: 'networkidle' })
  await page.waitForSelector('select.select')
  const alignDocSelect = page.locator('select.select').first()
  await alignDocSelect.selectOption({ label: 'ADRP 1-03 陆军通用任务清单（Chapter 1 机动与机动战）' })
  await page.waitForTimeout(700)
  const alignRows = await page.locator('tbody tr').count()
  const alignTotalText = await page.locator('.text-sm.text-muted').filter({ hasText: '共 ' }).first().textContent()
  const alignPager = await page.locator('.pager').first().textContent()
  const firstRow = await page.locator('tbody tr').first().textContent()
  log('ALIGN_LIST', {
    renderedRows: alignRows,
    totalText: alignTotalText?.trim(),
    pager: alignPager?.trim(),
    firstRow: firstRow?.replace(/\s+/g, ' ').trim().slice(0, 180),
  })
  await shot('11-alignment-list.png')

  // 分页：下一页首行序号应为 21
  await page.locator('.pager').getByRole('button', { name: '下一页' }).click()
  await page.waitForTimeout(500)
  const page2First = await page.locator('tbody tr').first().locator('td').first().textContent()
  log('ALIGN_PAGINATION', { page2FirstIndex: page2First?.trim() })
  await page.locator('.pager').getByRole('button', { name: '上一页' }).click()
  await page.waitForTimeout(400)

  // 筛选分类 new
  const matchSelect = page.locator('select.select').nth(1)
  await matchSelect.selectOption('new')
  await page.waitForTimeout(500)
  const filteredTotal = await page.locator('.text-sm.text-muted').filter({ hasText: '共 ' }).first().textContent()
  log('ALIGN_FILTER', { matchType: 'new', totalText: filteredTotal?.trim() })
  await page.getByRole('button', { name: '清除筛选' }).click()
  await page.waitForTimeout(400)

  // 重新分析：幂等，不应新增候选
  const beforeAnalyze = await page.locator('.text-sm.text-muted').filter({ hasText: '共 ' }).first().textContent()
  await page.getByRole('button', { name: /分析对齐/ }).click()
  await page.waitForTimeout(1200)
  const afterAnalyze = await page.locator('.text-sm.text-muted').filter({ hasText: '共 ' }).first().textContent()
  log('ALIGN_ANALYZE', { before: beforeAnalyze?.trim(), after: afterAnalyze?.trim(), toast: await toastText() })

  // 人工决策：采纳第一条（真实写回），检查合并按钮是否存在
  const mergeButtons = await page.locator('button').filter({ hasText: /合并/ }).count()
  const firstApprove = page.locator('tbody tr').first().getByRole('button', { name: '采纳' })
  await firstApprove.click()
  await page.waitForTimeout(700)
  const firstDecision = await page.locator('tbody tr').first().locator('td').nth(6).textContent()
  log('ALIGN_DECISION', {
    mergeButtonCount: mergeButtons,
    decisionBadge: firstDecision?.trim(),
    toast: await toastText(),
  })
  await shot('12-alignment-decision.png')
} catch (e) {
  log('FATAL', { error: String(e) })
  await shot('99-fatal.png')
} finally {
  records.push({ tag: 'CONSOLE_ERRORS', errors: consoleErrors.slice(0, 30) })
  records.push({ tag: 'PAGE_ERRORS', errors: pageErrors.slice(0, 30) })
  records.push({ tag: 'API_FAILURES', failures: apiFailures.slice(0, 50) })
  fs.writeFileSync(OUT, JSON.stringify(records, null, 2), 'utf-8')
  console.log('OUTPUT', OUT)
  await browser.close()
}
