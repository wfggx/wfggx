import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
const BASE = 'http://127.0.0.1:5173'
const OUT = path.resolve('frontend/.e2e-shots/walkthrough-application')
fs.mkdirSync(OUT, { recursive: true })
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const browser = await chromium.launch({ headless: true, executablePath: CHROME })
const ctx = await browser.newContext({ viewport: { width: 1680, height: 1050 } })
const page = await ctx.newPage()
const errors = []
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
page.on('pageerror', e => errors.push(String(e)))
try {
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(u => !u.pathname.includes('/login'))
  const t0 = Date.now()
  await page.goto(`${BASE}/`, { waitUntil: 'networkidle' })
  await page.waitForSelector('.sit-svg', { timeout: 20000 })
  console.log('LOAD_MS', Date.now() - t0)
  await page.waitForTimeout(1200)
  console.log('COUNTS', JSON.stringify({
    nodes: await page.locator('.sit-node').count(),
    hits: await page.locator('.sit-hit').count(),
    edges: await page.locator('.sit-svg line, .sit-svg path').count(),
    modes: await page.locator('.sit-mode').allTextContents(),
    tools: await page.locator('.sit-tool').allTextContents(),
    domainGroups: await page.locator('.sit-left .sit-domains').count(),
    docButtons: await page.locator('.sit-left .sit-domains').nth(1).locator('button').allTextContents(),
    hud: await page.locator('.sit-hud-stats').innerText(),
  }))
  await page.screenshot({ path: path.join(OUT, 'probe-home.png'), fullPage: true })
  await page.locator('.sit-node').first().click({ force: true })
  await page.waitForTimeout(500)
  console.log('PROFILE', JSON.stringify({
    hasProfile: await page.locator('.sit-profile').count(),
    text: (await page.locator('.sit-right').innerText()).slice(0, 1200),
    selectedLabel: await page.locator('.sit-profile h3').allTextContents(),
    sourcePanel: await page.locator('.sit-source-wrap').count(),
  }))
  await page.screenshot({ path: path.join(OUT, 'probe-profile.png'), fullPage: true })
  console.log('ERRORS', JSON.stringify(errors.slice(0, 20)))
} catch (e) {
  console.error('FAILED', e)
  console.log('ERRORS', JSON.stringify(errors.slice(0, 20)))
  process.exitCode = 1
} finally { await browser.close() }
