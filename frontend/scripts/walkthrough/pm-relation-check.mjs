/** 文档关系写入/回显验证：新建一条临时关系，UI 确认后删除，恢复原状。 */
import { chromium } from 'playwright'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url))
const BASE = 'http://127.0.0.1:5173'
const API = 'http://127.0.0.1:8765/api/v1'
const CHROME = 'C:/Users/ggx/AppData/Local/ms-playwright/chromium_headless_shell-1148/chrome-win/headless_shell.exe'
const SHOTS = path.resolve(SCRIPT_DIR, '..', '..', '.e2e-shots', 'walkthrough-process')
const OUT = path.join(SCRIPT_DIR, 'pm-relation-results.json')

const login = await fetch(`${API}/auth/login`, {
  method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'admin', password: 'Admin@12345' }),
}).then(r => r.json())
const token = login.data.access_token
const H = { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }

let relationId = null
const result = {}
try {
  const add = await fetch(`${API}/documents/1/relations`, {
    method: 'POST', headers: H,
    body: JSON.stringify({ targetId: 3, relationType: 'reference', note: '走查临时关系' }),
  })
  result.addStatus = add.status
  result.addResponse = await add.json()
  relationId = result.addResponse?.data?.id ?? null

  const launchOpts = { headless: true }
  if (fs.existsSync(CHROME)) launchOpts.executablePath = CHROME
  const browser = await chromium.launch(launchOpts)
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 1000 } })
  const page = await ctx.newPage()
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' })
  await page.locator('.demo-account').click()
  await page.locator('button[type=submit]').click()
  await page.waitForURL(url => !url.pathname.includes('/login'))
  await page.goto(`${BASE}/documents`, { waitUntil: 'networkidle' })
  await page.waitForSelector('table.data-table tbody tr')
  await page.locator('table.data-table tbody tr').filter({ hasText: 'ADRP 1-03' }).first().locator('a').first().click()
  await page.waitForTimeout(500)
  const detail = page.locator('.card').last()
  await detail.getByRole('button', { name: /文档关系/ }).click()
  await page.waitForTimeout(600)
  result.uiRows = await detail.locator('tbody tr').count()
  result.uiText = (await detail.locator('tbody').textContent())?.replace(/\s+/g, ' ').trim().slice(0, 300)
  await page.screenshot({ path: path.join(SHOTS, '13-documents-relation-created.png'), fullPage: true })
  await browser.close()
} catch (e) {
  result.error = String(e)
} finally {
  if (relationId !== null) {
    const del = await fetch(`${API}/documents/1/relations/${relationId}`, {
      method: 'DELETE', headers: H,
    })
    result.deleteStatus = del.status
    result.deleteResponse = await del.json()
  }
  fs.writeFileSync(OUT, JSON.stringify(result, null, 2), 'utf-8')
  console.log(JSON.stringify(result, null, 2))
}
