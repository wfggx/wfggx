/** 知识大脑节点编辑→校核→实例回写闭环验证（写入后完整还原） */
import { chromium } from 'playwright'
// 模块依赖：节点，供本文件使用
import fs from 'node:fs'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'
// 声明 API：后端接口客户端
const API = 'http://127.0.0.1:8765/api/v1'
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve('../.e2e-shots/walkthrough-application')
// 处理fs.mkdirSync(OUT, { recursive: true })
fs.mkdirSync(OUT, { recursive: true })
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 login：请求头
const login = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
  // 调用后端接口：请求体、JSON 编解码，获取或写入真实数据
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }) }).then(r => r.json())
// 声明 H：保存当前计算或界面状态
const H = { Authorization: `Bearer ${login.data.access_token}`, 'Content-Type': 'application/json' }
// 声明 r：函数要素、请求头、后端接口客户端
async function api(p, opts = {}) { const r = await fetch(`${API}${p}`, { ...opts, headers: { ...H, ...(opts.headers || {}) } }); return r.json() }
// 声明 log：控制台输出、JSON 编解码
const log = (k, v) => console.log(k, JSON.stringify(v))
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1680, height: 1050 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = [], toasts = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))
// 声明 graphResp：保存当前计算或界面状态
let graphResp = null, saveResp = null
// 定义处理逻辑：响应、页码，封装可复用行为
page.on('response', async r => {
  // 条件分支：图谱、后端接口客户端，按判定结果选择执行路径
  if (/\/api\/v1\/graph\?/.test(r.url())) { try { graphResp = await r.json() } catch {} }
  // 条件分支：HTTP 请求封装、图谱、后端接口客户端，按判定结果选择执行路径
  if (/\/api\/v1\/graph\/edits$/.test(r.url()) && r.request().method() === 'POST') { try { saveResp = await r.json() } catch {} }
})
// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click(); await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'))
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.sit-svg'); await page.waitForTimeout(900)
  // 声明 nodes：保存当前计算或界面状态
  const nodes = graphResp?.data?.nodes || []
  // 声明 cloud：页码
  const cloud = page.locator('.sit-cloud-item')
  const label = await cloud.nth(1).getAttribute('title') // 避开第 1 个可能被其他走查修改
  // 声明 target：知识实例、中文字段标签映射
  const target = nodes.find(n => n.kind === 'instance' && n.label === label) || nodes.find(n => n.kind === 'instance')
  // 条件分支：if (!target) throw new Error('未找到实例节点')，按判定结果选择执行路径
  if (!target) throw new Error('未找到实例节点')
  // 声明 refId：保存当前计算或界面状态
  const refId = target.refId
  // 声明 beforeDetail：知识实例、图谱、节点、后端接口客户端
  const beforeDetail = await api(`/graph/node/instance/${refId}`)
  // 声明 beforeLabel：中文字段标签映射、节点
  const beforeLabel = beforeDetail.data?.label || beforeDetail.data?.node?.label || target.label
  // 处理中文字段标签映射
  log('TARGET', { nodeId: target.id, label: target.label, refId, beforeLabel,
    // 处理对象工具
    detailKeys: Object.keys(beforeDetail.data || {}).slice(0, 12) })

  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '编辑图谱' }).click()
  // 调用后端接口：中文字段标签映射、页码，获取或写入真实数据
  await page.locator('.sit-cloud-item', { hasText: label.slice(0, 8) }).first().click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(300)
  // 声明 renameInput：中文字段标签映射、页码、节点
  const renameInput = page.locator('.node-edit-panel .field').filter({ has: page.locator('label', { hasText: '重命名' }) }).locator('input')
  // 声明 tempLabel：日期时间
  const tempLabel = `走查回写_${Date.now().toString().slice(-6)}`
  // 调用后端接口：await renameInput.fill(tempLabel)，获取或写入真实数据
  await renameInput.fill(tempLabel)
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(200)
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'edit-01-panel.png'), fullPage: true })
  // 调用后端接口：名称、页码、节点，获取或写入真实数据
  await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(900)
  // 声明 saveData：保存当前计算或界面状态
  const saveData = saveResp?.data || {}
  // 声明 written：保存当前计算或界面状态
  const written = (saveData.dataSync?.nodesWritten || []).find(w => w.nodeId === target.id)
  // 处理校核验证、编码
  log('SAVE_RENAME', { saveRespStatus: saveResp?.code, validation: saveData.validation,
    // 处理nodesWritten: saveData.dataSync?.nodesWritten?.length,
    nodesWritten: saveData.dataSync?.nodesWritten?.length,
    // 处理ourNodeWritten: written || null, edgesWritten: saveData.dataSync
    ourNodeWritten: written || null, edgesWritten: saveData.dataSync?.edgesWritten?.length,
    // 处理errors: saveData.dataSync?.errors?.slice(0, 3),
    errors: saveData.dataSync?.errors?.slice(0, 3),
    // 处理轻提示、页码
    toast: (await page.locator('.toast, [class*=toast]').allTextContents()).slice(0, 3) })
  // 声明 afterDetail：知识实例、图谱、节点、后端接口客户端
  const afterDetail = await api(`/graph/node/instance/${refId}`)
  // 声明 afterLabel：中文字段标签映射、节点
  const afterLabel = afterDetail.data?.label || afterDetail.data?.node?.label
  // 处理log('VERIFY_WRITEBACK', { beforeLabel, tempLabel, afterLabel, ok
  log('VERIFY_WRITEBACK', { beforeLabel, tempLabel, afterLabel, ok: afterLabel === tempLabel })
  // 调用后端接口：页码，获取或写入真实数据
  await page.screenshot({ path: path.join(OUT, 'edit-02-after-save.png'), fullPage: true })

  // 恢复名称
  await renameInput.fill(beforeLabel)
  // 调用后端接口：名称、页码、节点，获取或写入真实数据
  await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(800)
  // 声明 restored：知识实例、图谱、节点、后端接口客户端
  const restored = await api(`/graph/node/instance/${refId}`)
  // 处理中文字段标签映射、节点
  log('RESTORE_LABEL', { label: restored.data?.label || restored.data?.node?.label, ok: (restored.data?.label || restored.data?.node?.label) === beforeLabel })

  // 手工关系增删验证（两端均为实例节点时可回写）
  const sels = page.locator('.node-edit-panel select')
  // 声明 optionVals：保存当前计算或界面状态
  const optionVals = await sels.first().locator('option').evaluateAll(os => os.map(o => o.value).filter(Boolean))
  // 声明 instIds：知识实例
  const instIds = nodes.filter(n => n.kind === 'instance').map(n => n.id)
  // 声明 pair：保存当前计算或界面状态
  const pair = instIds.slice(0, 2)
  // 条件分支：if (pair.length === 2 && optionVals.includes(pair[0]) && opt，按判定结果选择执行路径
  if (pair.length === 2 && optionVals.includes(pair[0]) && optionVals.includes(pair[1])) {
    // 调用后端接口：await sels.nth(0).selectOption(pair[0]); await sels.nth(1).s，获取或写入真实数据
    await sels.nth(0).selectOption(pair[0]); await sels.nth(1).selectOption(pair[1])
    // 调用后端接口：名称、页码、节点，获取或写入真实数据
    await page.locator('.node-edit-panel').getByRole('button', { name: '添加关系' }).click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(200)
    // 调用后端接口：名称、页码、节点，获取或写入真实数据
    await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(800)
    // 声明 edgeData：保存当前计算或界面状态
    const edgeData = saveResp?.data || {}
    // 处理校核验证
    log('SAVE_EDGE_ADD', { validation: edgeData.validation,
      // 处理数值工具
      edgesWritten: (edgeData.dataSync?.edgesWritten || []).filter(e => e.source === Number(pair[0].split(':')[1]) && e.target === Number(pair[1].split(':')[1])),
      // 处理totalEdgesWritten: edgeData.dataSync?.edgesWritten?.length })
      totalEdgesWritten: edgeData.dataSync?.edgesWritten?.length })
    // 声明 del：页码、节点
    const del = page.locator('.node-edit-links .badge').filter({ hasText: '→' }).first().locator('button')
    // 条件分支：页码，按判定结果选择执行路径
    if (await del.count()) { await del.click(); await page.waitForTimeout(150) }
    // 调用后端接口：名称、页码、节点，获取或写入真实数据
    await page.locator('.node-edit-panel').getByRole('button', { name: '保存修订' }).click()
    // 调用后端接口：页码，获取或写入真实数据
    await page.waitForTimeout(800)
    // 处理校核验证
    log('SAVE_EDGE_REMOVE', { validation: saveResp?.data?.validation,
      // 处理deletedWritten: (saveResp?.data?.dataSync?.edgesWritten || []).f
      deletedWritten: (saveResp?.data?.dataSync?.edgesWritten || []).filter(e => e.deleted).length })
  }
  // 清理编辑层，恢复默认布局
  await page.locator('.node-edit-panel').getByRole('button', { name: '恢复默认' }).click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(700)
  // 声明 finalEdits：图谱、后端接口客户端
  const finalEdits = await api('/graph/edits')
  // 声明 finalDetail：知识实例、图谱、节点、后端接口客户端
  const finalDetail = await api(`/graph/node/instance/${refId}`)
  // 处理中文字段标签映射、节点
  log('CLEANUP', { edits: finalEdits.data?.data, labelRestored: finalDetail.data?.label || finalDetail.data?.node?.label })
  // 处理log('ERRORS', errors.slice(0, 20))
  log('ERRORS', errors.slice(0, 20))
  // 处理控制台输出
  console.log('DONE')
// 处理} catch (e) {
} catch (e) {
  // 处理控制台输出
  console.error('FAILED', e)
  // 处理log('ERRORS', errors.slice(0, 20))
  log('ERRORS', errors.slice(0, 20))
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally { await browser.close() }
} finally { await browser.close() }
