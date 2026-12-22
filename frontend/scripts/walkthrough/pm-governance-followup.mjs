/** 补测：候选确认、实例归属真实回写、重复决策、证据计数。 */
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
// 声明 SHOT_DIR：保存当前计算或界面状态
const SHOT_DIR = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-governance')
// 处理fs.mkdirSync(SHOT_DIR, { recursive: true })
fs.mkdirSync(SHOT_DIR, { recursive: true })
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch({ headless: true, ...(fs.existsSync(CHROME) ? { executablePath: CHROME } : {}) })
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 logs：保存当前计算或界面状态
const logs = { checks: [], responses: [], errors: [] }
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') logs.errors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => logs.errors.push(String(e)))
// 定义处理逻辑：响应、页码，封装可复用行为
page.on('response', async r => {
  // 条件分支：HTTP 请求封装、后端接口客户端，按判定结果选择执行路径
  if (r.url().includes('/api/v1/') && (r.request().method() !== 'GET')) {
    // 声明 请求体：请求体
    let body = null
    try { body = await r.json() } catch { /* ignore */ }
    // 调用后端接口：HTTP 请求封装、状态、请求体，获取或写入真实数据
    logs.responses.push({ url: r.url(), method: r.request().method(), status: r.status(), body })
  }
})
// 声明 log：结构化载荷、控制台输出、名称、JSON 编解码
const log = (name, payload) => { logs.checks.push({ name, payload }); console.log(name, JSON.stringify(payload)) }
// 声明 后端接口客户端：页码、请求体、后端接口客户端
const api = (pathname, method = 'GET', body) => page.evaluate(async ({ pathname, method, body }) => {
  // 声明 令牌：会话存储、令牌
  const token = sessionStorage.getItem('dkg.access')
  // 声明 res：后端接口客户端
  const res = await fetch('/api/v1' + pathname, {
    // 处理请求头、令牌
    method, headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
    // 处理请求体、JSON 编解码
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  let env = null; try { env = await res.json() } catch { /* ignore */ }
  // 返回状态、编码，交付给调用方或渲染层
  return { status: res.status, code: env?.code, data: env?.data, message: env?.message }
// 处理请求体
}, { pathname, method, body })
// 声明 轻提示：轻提示
const toast = async () => {
  // 声明 t：轻提示、页码
  const t = page.locator('.toast').last()
  // 返回return await t.count() ? (await t.textContent() || '').trim(，交付给调用方或渲染层
  return await t.count() ? (await t.textContent() || '').trim() : ''
}
// 声明 shot：页码
const shot = async n => { await page.screenshot({ path: path.join(SHOT_DIR, n + '.png'), fullPage: true }) }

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

  // ---- 术语候选修订 + 确认发布（先把每页条数设为 100，避免停留在第 2 页） ----
  await page.goto(`${BASE}/terms`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.pager select')
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.pager select').first().selectOption('100')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(400)
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /待确认候选/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 candRow：能力、页码
  const candRow = page.locator('.data-table tbody tr').filter({ hasText: 'capability' }).first()
  // 处理页码
  log('CANDIDATE_ROW', { count: await candRow.count(), pager: await page.locator('.pager').first().innerText() })
  // 条件分支：if (await candRow.count()) {，按判定结果选择执行路径
  if (await candRow.count()) {
    // 调用后端接口：名称，获取或写入真实数据
    await candRow.getByRole('button', { name: /修订/ }).click()
    // 声明 card：页码
    const card = page.locator('.card').filter({ hasText: '修订候选' }).last()
    // 声明 ins：保存当前计算或界面状态
    const ins = card.locator('input.input')
    // 调用后端接口：await ins.nth(0).fill('能力')，获取或写入真实数据
    await ins.nth(0).fill('能力')
    // 调用后端接口：能力，获取或写入真实数据
    await ins.nth(1).fill('capability')
    // 调用后端接口：await ins.nth(2).fill('Capability')，获取或写入真实数据
    await ins.nth(2).fill('Capability')
    // 调用后端接口：await ins.nth(3).fill('候选术语人工修订后确认')，获取或写入真实数据
    await ins.nth(3).fill('候选术语人工修订后确认')
    // 调用后端接口：名称，获取或写入真实数据
    await card.getByRole('button', { name: '保存修订' }).click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(600)
    // 处理分页上限、轻提示、页码、后端接口客户端
    log('CANDIDATE_EDIT', { toast: await toast(), api: await api('/terms?workflowStatus=candidate&page=1&limit=10') })
    // 调用后端接口：await shot('terms-candidate-edit-followup')，获取或写入真实数据
    await shot('terms-candidate-edit-followup')
    // 声明 row2：页码
    const row2 = page.locator('.data-table tbody tr').filter({ hasText: '能力' }).first()
    // 调用后端接口：名称，获取或写入真实数据
    await row2.getByRole('button', { name: /确认发布/ }).click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(700)
    // 处理分页上限、轻提示、页码、后端接口客户端
    log('CANDIDATE_CONFIRM', { toast: await toast(), api: await api('/terms?search=%E8%83%BD%E5%8A%9B&page=1&limit=10') })
    // 调用后端接口：await shot('terms-candidate-confirm-followup')，获取或写入真实数据
    await shot('terms-candidate-confirm-followup')
  }

  // ---- 实例归属真实回写：新增 Rule / 1.1.2 / CV-1 ----
  await page.goto(`${BASE}/instances`, { waitUntil: 'domcontentloaded' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.data-table tbody tr')
  // 声明 before：后端接口客户端
  const before = await api('/instances/1')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.locator('.data-table tbody tr').first().getByRole('button', { name: /修订/ }).click()
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '人工修订归属' }).click()
  // 声明 card：页码
  const card = page.locator('.card').filter({ hasText: '人工修订' }).last()
  // 声明 ins：保存当前计算或界面状态
  const ins = card.locator('input.input')
  // 调用后端接口：中文字段标签映射，获取或写入真实数据
  await ins.nth(0).fill(before.data.label)
  // 调用后端接口：英文标签，获取或写入真实数据
  await ins.nth(1).fill((before.data.labelEn || '') + ' [E2E2]')
  // 调用后端接口：领域来源集合，获取或写入真实数据
  await ins.nth(2).fill([...(before.data.domains || []), 'Rule'].join(','))
  // 调用后端接口：await ins.nth(3).fill([...(before.data.tasks || []), '1.1.2'，获取或写入真实数据
  await ins.nth(3).fill([...(before.data.tasks || []), '1.1.2'].join(','))
  // 调用后端接口：await ins.nth(4).fill([...(before.data.views || []), 'CV-1']，获取或写入真实数据
  await ins.nth(4).fill([...(before.data.views || []), 'CV-1'].join(','))
  // 调用后端接口：名称，获取或写入真实数据
  await card.getByRole('button', { name: '保存修订' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 after：后端接口客户端
  const after = await api('/instances/1')
  // 处理轻提示
  log('INSTANCE_EDIT_RELATIONS', { before: before.data, after: after.data, toast: await toast() })
  // 调用后端接口：await shot('instances-edit-relations-followup')，获取或写入真实数据
  await shot('instances-edit-relations-followup')

  // ---- 证据计数不一致核查（#51） ----
  await page.locator('input[placeholder="搜索标签…"]').fill('第1.1条执行战术单位动员')
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 rows：页码
  const rows = page.locator('.data-table tbody tr')
  // 调用后端接口：await (await rows.count() >= 2 ? rows.nth(1) : rows.first())，获取或写入真实数据
  await (await rows.count() >= 2 ? rows.nth(1) : rows.first()).locator('a').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 evidenceUi：页码
  const evidenceUi = await page.evaluate(() => {
    // 声明 heads：浏览器文档对象、标题
    const heads = [...document.querySelectorAll('.card-title')].map(e => e.innerText.replace(/\s+/g, ' ').trim())
    // 返回return {，交付给调用方或渲染层
    return {
      // 处理evidenceHead: heads.find(t => t.includes('证据锚点')) || '',
      evidenceHead: heads.find(t => t.includes('证据锚点')) || '',
      // 处理浏览器文档对象、证据锚点
      evidenceItems: document.querySelectorAll('.evidence-item').length,
      // 遍历处理：浏览器文档对象、标题，逐项生成或校验结果
      sourceDims: [...document.querySelectorAll('.src-group-title')].map(e => e.innerText.replace(/\s+/g, ' ').trim()),
      // 处理浏览器文档对象、请求体
      nullLiteralInBody: /\bnull\b/i.test(document.body.innerText || ''),
    }
  })
  // 声明 evidenceApi：证据锚点、后端接口客户端
  const evidenceApi = await api('/instances/51/evidence')
  // 处理状态、后端接口客户端
  log('EVIDENCE_COUNT_CHECK', { ui: evidenceUi, api: { status: evidenceApi.status, len: evidenceApi.data?.length, first: evidenceApi.data?.[0] } })
  // 调用后端接口：证据锚点，获取或写入真实数据
  await shot('instances-evidence-count-followup')

  // ---- 重复候选：扫描 + 单项忽略，记录网络响应 ----
  await page.getByRole('button', { name: /冲突与重复/ }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(500)
  // 声明 dupBefore：分页上限、页码、后端接口客户端
  const dupBefore = await api('/instances/duplicates?page=1&limit=100')
  // 声明 scanRespP：页码
  const scanRespP = page.waitForResponse(r => r.url().includes('/instances/duplicates/scan'), { timeout: 10000 }).catch(() => null)
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: /重新扫描/ }).click()
  // 声明 scanResp：保存当前计算或界面状态
  const scanResp = await scanRespP
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 声明 dupAfter：分页上限、页码、后端接口客户端
  const dupAfter = await api('/instances/duplicates?page=1&limit=100')
  // 处理log('DUPLICATE_SCAN', {
  log('DUPLICATE_SCAN', {
    // 处理轻提示
    toast: await toast(),
    // 处理响应、状态、请求体
    response: scanResp ? { status: scanResp.status(), body: await scanResp.json().catch(() => null) } : null,
    // 处理总条数
    beforeTotal: dupBefore.data?.total, afterTotal: dupAfter.data?.total,
  })
  // 调用后端接口：await shot('instances-duplicates-scan-followup')，获取或写入真实数据
  await shot('instances-duplicates-scan-followup')

  // 声明 dupRow：名称、页码
  const dupRow = page.locator('.data-table tbody tr').filter({ has: page.getByRole('button', { name: '忽略' }) }).first()
  // 声明 dupText：保存当前计算或界面状态
  const dupText = await dupRow.count() ? (await dupRow.innerText()).replace(/\s+/g, ' ').slice(0, 200) : ''
  // 声明 decRespP：页码
  const decRespP = page.waitForResponse(r => r.url().includes('/instances/duplicates/') && r.url().includes('/decide'), { timeout: 10000 }).catch(() => null)
  // 条件分支：名称，按判定结果选择执行路径
  if (await dupRow.count()) await dupRow.getByRole('button', { name: '忽略' }).click()
  // 声明 decResp：保存当前计算或界面状态
  const decResp = await decRespP
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(600)
  // 处理log('DUPLICATE_DECISION', {
  log('DUPLICATE_DECISION', {
    // 处理轻提示
    toast: await toast(), rowText: dupText,
    // 处理响应、状态、请求体
    response: decResp ? { status: decResp.status(), body: await decResp.json().catch(() => null) } : null,
    // 处理分页上限、页码、后端接口客户端
    api: await api('/instances/duplicates?page=1&limit=100'),
  })
  // 调用后端接口：await shot('instances-duplicate-decision-followup')，获取或写入真实数据
  await shot('instances-duplicate-decision-followup')

  // 处理log('ERRORS', logs.errors.slice(0, 20))
  log('ERRORS', logs.errors.slice(0, 20))
// 处理} catch (e) {
} catch (e) {
  // 处理字符串工具
  log('FATAL', { message: String(e), stack: String(e?.stack || '') })
  try { await shot('followup-fatal') } catch { /* ignore */ }
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally {
} finally {
  // 处理JSON 编解码
  fs.writeFileSync(path.join(SHOT_DIR, 'browser-followup-log.json'), JSON.stringify(logs, null, 2), 'utf8')
  // 调用后端接口：await browser.close()，获取或写入真实数据
  await browser.close()
  // 处理控制台输出
  console.log('DONE')
}
