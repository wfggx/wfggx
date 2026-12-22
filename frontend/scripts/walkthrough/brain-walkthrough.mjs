/** 知识大脑（/）真实数据浏览器走查：模式/筛选/聚焦/热区/缩放平移，只读不写库 */
import { chromium } from 'playwright'
// 模块依赖：节点，供本文件使用
import fs from 'node:fs'
// 模块依赖：节点，供本文件使用
import path from 'node:path'
// 声明 BASE：保存当前计算或界面状态
const BASE = 'http://127.0.0.1:5173'
// 声明 OUT：保存当前计算或界面状态
const OUT = path.resolve('../.e2e-shots/walkthrough-application')
// 处理fs.mkdirSync(OUT, { recursive: true })
fs.mkdirSync(OUT, { recursive: true })
// 声明 CHROME：保存当前计算或界面状态
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
// 声明 browser：保存当前计算或界面状态
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
// 声明 ctx：保存当前计算或界面状态
const ctx = await browser.newContext({ viewport: { width: 1680, height: 1050 } })
// 声明 页码：页码
const page = await ctx.newPage()
// 声明 errors：保存当前计算或界面状态
const errors = [], badResponses = []
// 定义处理逻辑：控制台输出、页码，封装可复用行为
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
// 处理字符串工具、页码
page.on('pageerror', e => errors.push(String(e)))
// 定义处理逻辑：响应、状态、页码，封装可复用行为
page.on('response', r => { if (r.status() >= 400) badResponses.push(`${r.status()} ${r.url().replace(BASE, '')}`) })
// 声明 graphResp：保存当前计算或界面状态
let graphResp = null
// 定义处理逻辑：响应、页码，封装可复用行为
page.on('response', async r => {
  // 条件分支：图谱、后端接口客户端，按判定结果选择执行路径
  if (/\/api\/v1\/graph\?/.test(r.url())) { try { graphResp = await r.json() } catch {} }
})
// 声明 log：控制台输出、JSON 编解码
const log = (k, v) => console.log(k, JSON.stringify(v))
// 声明 shot：页码
const shot = async n => { await page.screenshot({ path: path.join(OUT, n), fullPage: true }) }
// 声明 foot：页码
const foot = async () => (await page.locator('.sit-stage-foot').innerText()).replace(/\n/g, ' | ')
// 声明 nodes：页码、节点
const nodes = async () => page.locator('.sit-node').count()
// 异常保护：try {，避免界面崩溃
try {
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('.demo-account').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.locator('button[type=submit]').click()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForURL(u => !u.pathname.includes('/login'))
  // 声明 t0：日期时间
  const t0 = Date.now()
  // 调用后端接口：页码，获取或写入真实数据
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForSelector('.sit-svg', { timeout: 20000 })
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(1000)
  // 处理日期时间
  log('LOAD', { ms: Date.now() - t0, nodes: await nodes(), foot: await foot(),
    // 处理页码
    hud: (await page.locator('.sit-hud-stats').innerText()).replace(/\n/g, ' ') })
  // 声明 gd：保存当前计算或界面状态
  const gd = graphResp?.data || {}
  // 处理log('GRAPH_NETWORK', { nodes: gd.nodes?.length, edges: gd.edges?
  log('GRAPH_NETWORK', { nodes: gd.nodes?.length, edges: gd.edges?.length, stats: gd.stats,
    // 处理知识实例
    instancesShown: gd.nodes?.filter(n => n.kind === 'instance').length })
  // 调用后端接口：await shot('brain-01-initial.png')，获取或写入真实数据
  await shot('brain-01-initial.png')

  // ---- 5 种模式 ----
  const modeBtns = page.locator('.sit-mode')
  // 声明 modes：保存当前计算或界面状态
  const modes = await modeBtns.allTextContents()
  // 声明 i：保存当前计算或界面状态
  for (let i = 0; i < modes.length; i++) {
    // 调用后端接口：页码，获取或写入真实数据
    await modeBtns.nth(i).click(); await page.waitForTimeout(450)
    // 处理名称
    log('MODE', { i, name: modes[i], nodes: await nodes(), foot: await foot(),
      // 处理页码
      paths: await page.locator('.sit-svg path').count(), lines: await page.locator('.sit-svg line').count() })
    // 条件分支：if (i === 1 || i === 4) await shot(`brain-02-mode-${i}.png`)，按判定结果选择执行路径
    if (i === 1 || i === 4) await shot(`brain-02-mode-${i}.png`)
  }
  // 调用后端接口：页码，获取或写入真实数据
  await modeBtns.first().click(); await page.waitForTimeout(300)

  // ---- 左侧筛选 ----
  const baseN = await nodes()
  // 声明 kindBtn：页码
  const kindBtn = page.locator('.sit-left .sit-tag').first()
  // 调用后端接口：页码，获取或写入真实数据
  await kindBtn.click(); await page.waitForTimeout(350)
  // 处理中文字段标签映射
  log('FILTER_KIND_OFF', { before: baseN, after: await nodes(), label: await kindBtn.innerText() })
  // 调用后端接口：await shot('brain-03-kind-filter.png')，获取或写入真实数据
  await shot('brain-03-kind-filter.png')
  // 调用后端接口：页码，获取或写入真实数据
  await kindBtn.click(); await page.waitForTimeout(300)

  // 声明 domainBtns：领域来源集合、页码
  const domainBtns = page.locator('.sit-left .sit-domains').first().locator('button')
  // 声明 domainLabels：保存当前计算或界面状态
  const domainLabels = await domainBtns.allTextContents()
  // 声明 land：保存当前计算或界面状态
  const land = domainBtns.filter({ hasText: '陆域' }).first()
  // 条件分支：if (await land.count()) {，按判定结果选择执行路径
  if (await land.count()) {
    // 调用后端接口：页码，获取或写入真实数据
    await land.click(); await page.waitForTimeout(350)
    // 处理中文字段标签映射
    log('FILTER_DOMAIN', { before: await nodes(), after: await nodes(), label: await land.innerText(), foot: await foot() })
    // 调用后端接口：领域来源，获取或写入真实数据
    await shot('brain-04-domain-filter.png')
    // 调用后端接口：页码，获取或写入真实数据
    await domainBtns.first().click(); await page.waitForTimeout(300)
  // 处理领域来源集合
  } else log('FILTER_DOMAIN', { domains: domainLabels.slice(0, 12), note: '无陆域按钮' })

  // 声明 docBtns：领域来源集合、页码
  const docBtns = page.locator('.sit-left .sit-domains').nth(1).locator('button')
  // 声明 ATP 条令：ATP 条令
  const atp = docBtns.filter({ hasText: 'ATP' }).first()
  // 调用后端接口：页码、ATP 条令，获取或写入真实数据
  await atp.click(); await page.waitForTimeout(550)
  // 声明 docReq：保存当前计算或界面状态
  const docReq = graphResp?.data || {}
  // 处理中文字段标签映射、ATP 条令
  log('FILTER_DOC', { label: await atp.innerText(), nodes: await nodes(), foot: await foot(),
    // 处理页码
    focusBadge: await page.locator('.sit-focus-doc').count() ? await page.locator('.sit-focus-doc').innerText() : '',
    // 处理知识实例
    netNodes: docReq.nodes?.length, netInstances: docReq.nodes?.filter(n => n.kind === 'instance').length,
    // 处理netStats: docReq.stats })
    netStats: docReq.stats })
  // 调用后端接口：await shot('brain-05-doc-filter.png')，获取或写入真实数据
  await shot('brain-05-doc-filter.png')
  // 调用后端接口：页码，获取或写入真实数据
  await docBtns.first().click(); await page.waitForTimeout(450)

  // ---- 搜索与空状态 ----
  const search = page.locator('.sit-search input')
  // 调用后端接口：页码，获取或写入真实数据
  await search.fill('机动'); await page.locator('.sit-search button').click(); await page.waitForTimeout(400)
  // 处理log('SEARCH_HIT', { nodes: await nodes(), foot: await foot() })
  log('SEARCH_HIT', { nodes: await nodes(), foot: await foot() })
  // 调用后端接口：页码，获取或写入真实数据
  await search.fill('ZZZ_NOT_EXIST_走查'); await page.locator('.sit-search button').click(); await page.waitForTimeout(400)
  // 处理log('SEARCH_EMPTY', { nodes: await nodes(), foot: await foot(),
  log('SEARCH_EMPTY', { nodes: await nodes(), foot: await foot(),
    // 处理页码
    stageText: (await page.locator('.sit-stage').innerText()).slice(-260) })
  // 调用后端接口：await shot('brain-06-empty-search.png')，获取或写入真实数据
  await shot('brain-06-empty-search.png')
  // 调用后端接口：名称、页码，获取或写入真实数据
  await page.getByRole('button', { name: '重置', exact: true }).click(); await page.waitForTimeout(500)

  // ---- 聚焦邻域 ----
  const cloud = page.locator('.sit-cloud-item')
  // 条件分支：if (await cloud.count()) {，按判定结果选择执行路径
  if (await cloud.count()) {
    // 声明 c：保存当前计算或界面状态
    const c = cloud.first()
    // 声明 cLabel：标题
    const cLabel = await c.getAttribute('title')
    // 调用后端接口：页码，获取或写入真实数据
    await c.click(); await page.waitForTimeout(350)
    // 声明 selLabel：页码
    const selLabel = await page.locator('.sit-profile h3').innerText().catch(() => '')
    // 声明 allN：保存当前计算或界面状态
    const allN = await nodes()
    // 声明 h1：页码
    const h1 = page.locator('.sit-tool', { hasText: '1 跳' })
    // 调用后端接口：页码，获取或写入真实数据
    await h1.click(); await page.waitForTimeout(350)
    // 声明 n1：保存当前计算或界面状态
    const n1 = await nodes(), f1 = await foot()
    // 调用后端接口：await shot('brain-07-focus1.png')，获取或写入真实数据
    await shot('brain-07-focus1.png')
    // 声明 h2：页码
    const h2 = page.locator('.sit-tool', { hasText: '2 跳' })
    // 调用后端接口：页码，获取或写入真实数据
    await h2.click(); await page.waitForTimeout(350)
    // 声明 n2：保存当前计算或界面状态
    const n2 = await nodes(), f2 = await foot()
    // 调用后端接口：await shot('brain-08-focus2.png')，获取或写入真实数据
    await shot('brain-08-focus2.png')
    // 调用后端接口：标题、页码，获取或写入真实数据
    await page.locator('.sit-tool[title="显示全部节点"]').click(); await page.waitForTimeout(300)
    // 处理log('FOCUS', { cloudLabel: cLabel, selected: selLabel, allN, n1,
    log('FOCUS', { cloudLabel: cLabel, selected: selLabel, allN, n1, n2, n1Foot: f1, n2Foot: f2,
      // 处理restored: await nodes() })
      restored: await nodes() })
  }

  // ---- 命中热区：抽样点击有标签的节点 ----
  const candidates = await page.evaluate(() => {
    // 声明 out：保存当前计算或界面状态
    const out = []
    // 定义处理逻辑：浏览器文档对象、节点，封装可复用行为
    document.querySelectorAll('.sit-node').forEach((g, idx) => {
      // 声明 t：DOM 查询、中文字段标签映射、节点
      const t = g.querySelector('.sit-node-label'), h = g.querySelector('.sit-hit')
      // 条件分支：if (!t || !h) return，按判定结果选择执行路径
      if (!t || !h) return
      // 声明 r：保存当前计算或界面状态
      const r = h.getBoundingClientRect()
      // 处理中文字段标签映射
      out.push({ idx, label: t.textContent, x: r.x + r.width / 2, y: r.y + r.height / 2, r: r.width / 2 })
    })
    // 返回return out，交付给调用方或渲染层
    return out
  })
  // 声明 sample：数学计算
  const sample = [candidates[0], candidates[Math.floor(candidates.length / 3)],
    // 处理数学计算
    candidates[Math.floor(candidates.length / 2)], candidates[candidates.length - 1]].filter(Boolean)
  // 声明 hitResults：保存当前计算或界面状态
  const hitResults = []
  // 遍历处理：for (const c of sample) {，逐项生成或校验结果
  for (const c of sample) {
    // 调用后端接口：页码，获取或写入真实数据
    await page.mouse.click(c.x, c.y); await page.waitForTimeout(220)
    // 声明 got：页码
    const got = await page.locator('.sit-profile h3').innerText().catch(() => '')
    // 处理中文字段标签映射
    hitResults.push({ expected: c.label, got, ok: got === c.label || c.label.startsWith(got?.slice(0, 12) || '@@') })
  }
  // 处理log('HIT_ZONE', { candidates: candidates.length, sample: hitResu
  log('HIT_ZONE', { candidates: candidates.length, sample: hitResults })
  // 调用后端接口：await shot('brain-09-hit-zone.png')，获取或写入真实数据
  await shot('brain-09-hit-zone.png')

  // ---- 缩放 / 平移 / 复位 ----
  const zoom = page.locator('.sit-tool-zoom')
  // 声明 g0：页码
  const g0 = await page.locator('.sit-svg > g').first().getAttribute('transform')
  // 声明 z0：保存当前计算或界面状态
  const z0 = await zoom.innerText()
  // 调用后端接口：标题、页码，获取或写入真实数据
  await page.locator('.sit-tool[title="放大"]').click(); await page.waitForTimeout(180)
  // 声明 z1：保存当前计算或界面状态
  const z1 = await zoom.innerText()
  // 声明 box：页码
  const box = await page.locator('.sit-svg').boundingBox()
  // 调用后端接口：页码，获取或写入真实数据
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
  // 调用后端接口：页码，获取或写入真实数据
  await page.mouse.wheel(0, -300); await page.waitForTimeout(220)
  // 声明 z2：保存当前计算或界面状态
  const z2 = await zoom.innerText()
  // 声明 gw：页码
  const gw = await page.locator('.sit-svg > g').first().getAttribute('transform')
  // 声明 px：保存当前计算或界面状态
  const px = box.x + 60, py = box.y + box.height - 80
  // 调用后端接口：页码，获取或写入真实数据
  await page.mouse.move(px, py); await page.mouse.down(); await page.mouse.move(px + 140, py - 60, { steps: 8 }); await page.mouse.up()
  // 调用后端接口：页码，获取或写入真实数据
  await page.waitForTimeout(220)
  // 声明 gp：页码
  const gp = await page.locator('.sit-svg > g').first().getAttribute('transform')
  // 调用后端接口：await shot('brain-10-zoom-pan.png')，获取或写入真实数据
  await shot('brain-10-zoom-pan.png')
  // 调用后端接口：标题、页码，获取或写入真实数据
  await page.locator('.sit-tool[title="复位视图"]').click(); await page.waitForTimeout(200)
  // 处理log('ZOOM_PAN', { z0, z1, z2, transformStart: g0, afterWheel: gw
  log('ZOOM_PAN', { z0, z1, z2, transformStart: g0, afterWheel: gw, afterPan: gp,
    // 处理页码
    afterReset: await page.locator('.sit-svg > g').first().getAttribute('transform') })

  // 处理log('ERRORS', errors.slice(0, 20))
  log('ERRORS', errors.slice(0, 20))
  // 处理log('BAD_RESPONSES', badResponses.slice(0, 20))
  log('BAD_RESPONSES', badResponses.slice(0, 20))
  // 处理控制台输出
  console.log('DONE')
// 处理} catch (e) {
} catch (e) {
  // 处理控制台输出
  console.error('FAILED', e)
  // 处理log('ERRORS', errors.slice(0, 20)); log('BAD_RESPONSES', badResp
  log('ERRORS', errors.slice(0, 20)); log('BAD_RESPONSES', badResponses.slice(0, 20))
  // 处理process.exitCode = 1
  process.exitCode = 1
// 处理} finally { await browser.close() }
} finally { await browser.close() }
