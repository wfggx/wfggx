/** 知识大脑（/）真实数据浏览器走查：模式/筛选/聚焦/热区/缩放平移，只读不写库 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
const BASE = 'http://127.0.0.1:5173'
const OUT = path.resolve('../.e2e-shots/walkthrough-application')
fs.mkdirSync(OUT, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
const ctx = await browser.newContext({ viewport: { width: 1680, height: 1050 } })
const page = await ctx.newPage()
const errors = [], badResponses = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('pageerror', e => errors.push(String(e)))
page.on('response', r => { if (r.status() >= 400) badResponses.push(`${r.status()} ${r.url().replace(BASE, '')}`) })
let graphResp = null
page.on('response', async r => {
  if (/\/api\/v1\/graph\?/.test(r.url())) { try { graphResp = await r.json() } catch {} }
})
const log = (k, v) => console.log(k, JSON.stringify(v))
const shot = async n => { await page.screenshot({ path: path.join(OUT, n), fullPage: true }) }
const foot = async () => (await page.locator('.sit-stage-foot').innerText()).replace(/\n/g, ' | ')
const nodes = async () => page.locator('.sit-node').count()
try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))
  const t0 = Date.now()
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.sit-svg', { timeout: 20000 })
  await page.waitForTimeout(1000)
  log('LOAD', { ms: Date.now() - t0, nodes: await nodes(), foot: await foot(),
    hud: (await page.locator('.sit-hud-stats').innerText()).replace(/\n/g, ' ') })
  const gd = graphResp?.data || {}
  log('GRAPH_NETWORK', { nodes: gd.nodes?.length, edges: gd.edges?.length, stats: gd.stats,
    instancesShown: gd.nodes?.filter(n => n.kind === 'instance').length })
  await shot('brain-01-initial.png')

  // ---- 5 种模式 ----
  const modeBtns = page.locator('.sit-mode')
  const modes = await modeBtns.allTextContents()
  for (let i = 0; i < modes.length; i++) {
    await modeBtns.nth(i).click(); await page.waitForTimeout(450)
    log('MODE', { i, name: modes[i], nodes: await nodes(), foot: await foot(),
      paths: await page.locator('.sit-svg path').count(), lines: await page.locator('.sit-svg line').count() })
    if (i === 1 || i === 4) await shot(`brain-02-mode-${i}.png`)
  }
  await modeBtns.first().click(); await page.waitForTimeout(300)

  // ---- 左侧筛选 ----
  const baseN = await nodes()
  const kindBtn = page.locator('.sit-left .sit-tag').first()
  await kindBtn.click(); await page.waitForTimeout(350)
  log('FILTER_KIND_OFF', { before: baseN, after: await nodes(), label: await kindBtn.innerText() })
  await shot('brain-03-kind-filter.png')
  await kindBtn.click(); await page.waitForTimeout(300)

  const domainBtns = page.locator('.sit-left .sit-domains').first().locator('button')
  const domainLabels = await domainBtns.allTextContents()
  const land = domainBtns.filter({ hasText: '陆域' }).first()
  if (await land.count()) {
    await land.click(); await page.waitForTimeout(350)
    log('FILTER_DOMAIN', { before: await nodes(), after: await nodes(), label: await land.innerText(), foot: await foot() })
    await shot('brain-04-domain-filter.png')
    await domainBtns.first().click(); await page.waitForTimeout(300)
  } else log('FILTER_DOMAIN', { domains: domainLabels.slice(0, 12), note: '无陆域按钮' })

  const docBtns = page.locator('.sit-left .sit-domains').nth(1).locator('button')
  const atp = docBtns.filter({ hasText: 'ATP' }).first()
  await atp.click(); await page.waitForTimeout(550)
  const docReq = graphResp?.data || {}
  log('FILTER_DOC', { label: await atp.innerText(), nodes: await nodes(), foot: await foot(),
    focusBadge: await page.locator('.sit-focus-doc').count() ? await page.locator('.sit-focus-doc').innerText() : '',
    netNodes: docReq.nodes?.length, netInstances: docReq.nodes?.filter(n => n.kind === 'instance').length,
    netStats: docReq.stats })
  await shot('brain-05-doc-filter.png')
  await docBtns.first().click(); await page.waitForTimeout(450)

  // ---- 搜索与空状态 ----
  const search = page.locator('.sit-search input')
  await search.fill('机动'); await page.locator('.sit-search button').click(); await page.waitForTimeout(400)
  log('SEARCH_HIT', { nodes: await nodes(), foot: await foot() })
  await search.fill('ZZZ_NOT_EXIST_走查'); await page.locator('.sit-search button').click(); await page.waitForTimeout(400)
  log('SEARCH_EMPTY', { nodes: await nodes(), foot: await foot(),
    stageText: (await page.locator('.sit-stage').innerText()).slice(-260) })
  await shot('brain-06-empty-search.png')
  await page.getByRole('button', { name: '重置', exact: true }).click(); await page.waitForTimeout(500)

  // ---- 聚焦邻域 ----
  const cloud = page.locator('.sit-cloud-item')
  if (await cloud.count()) {
    const c = cloud.first()
    const cLabel = await c.getAttribute('title')
    await c.click(); await page.waitForTimeout(350)
    const selLabel = await page.locator('.sit-profile h3').innerText().catch(() => '')
    const allN = await nodes()
    const h1 = page.locator('.sit-tool', { hasText: '1 跳' })
    await h1.click(); await page.waitForTimeout(350)
    const n1 = await nodes(), f1 = await foot()
    await shot('brain-07-focus1.png')
    const h2 = page.locator('.sit-tool', { hasText: '2 跳' })
    await h2.click(); await page.waitForTimeout(350)
    const n2 = await nodes(), f2 = await foot()
    await shot('brain-08-focus2.png')
    await page.locator('.sit-tool[title="显示全部节点"]').click(); await page.waitForTimeout(300)
    log('FOCUS', { cloudLabel: cLabel, selected: selLabel, allN, n1, n2, n1Foot: f1, n2Foot: f2,
      restored: await nodes() })
  }

  // ---- 命中热区：抽样点击有标签的节点 ----
  const candidates = await page.evaluate(() => {
    const out = []
    document.querySelectorAll('.sit-node').forEach((g, idx) => {
      const t = g.querySelector('.sit-node-label'), h = g.querySelector('.sit-hit')
      if (!t || !h) return
      const r = h.getBoundingClientRect()
      out.push({ idx, label: t.textContent, x: r.x + r.width / 2, y: r.y + r.height / 2, r: r.width / 2 })
    })
    return out
  })
  const sample = [candidates[0], candidates[Math.floor(candidates.length / 3)],
    candidates[Math.floor(candidates.length / 2)], candidates[candidates.length - 1]].filter(Boolean)
  const hitResults = []
  for (const c of sample) {
    await page.mouse.click(c.x, c.y); await page.waitForTimeout(220)
    const got = await page.locator('.sit-profile h3').innerText().catch(() => '')
    hitResults.push({ expected: c.label, got, ok: got === c.label || c.label.startsWith(got?.slice(0, 12) || '@@') })
  }
  log('HIT_ZONE', { candidates: candidates.length, sample: hitResults })
  await shot('brain-09-hit-zone.png')

  // ---- 缩放 / 平移 / 复位 ----
  const zoom = page.locator('.sit-tool-zoom')
  const g0 = await page.locator('.sit-svg > g').first().getAttribute('transform')
  const z0 = await zoom.innerText()
  await page.locator('.sit-tool[title="放大"]').click(); await page.waitForTimeout(180)
  const z1 = await zoom.innerText()
  const box = await page.locator('.sit-svg').boundingBox()
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
  await page.mouse.wheel(0, -300); await page.waitForTimeout(220)
  const z2 = await zoom.innerText()
  const gw = await page.locator('.sit-svg > g').first().getAttribute('transform')
  const px = box.x + 60, py = box.y + box.height - 80
  await page.mouse.move(px, py); await page.mouse.down(); await page.mouse.move(px + 140, py - 60, { steps: 8 }); await page.mouse.up()
  await page.waitForTimeout(220)
  const gp = await page.locator('.sit-svg > g').first().getAttribute('transform')
  await shot('brain-10-zoom-pan.png')
  await page.locator('.sit-tool[title="复位视图"]').click(); await page.waitForTimeout(200)
  log('ZOOM_PAN', { z0, z1, z2, transformStart: g0, afterWheel: gw, afterPan: gp,
    afterReset: await page.locator('.sit-svg > g').first().getAttribute('transform') })

  log('ERRORS', errors.slice(0, 20))
  log('BAD_RESPONSES', badResponses.slice(0, 20))
  console.log('DONE')
} catch (e) {
  console.error('FAILED', e)
  log('ERRORS', errors.slice(0, 20)); log('BAD_RESPONSES', badResponses.slice(0, 20))
  process.exitCode = 1
} finally { await browser.close() }
