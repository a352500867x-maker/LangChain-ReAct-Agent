import { chromium } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'

const baseURL = process.env.E2E_BASE_URL || 'http://127.0.0.1:8080'
const frameDir = resolve('../assets/demo-frames')
await mkdir(frameDir, { recursive: true })

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, deviceScaleFactor: 1 })
let frame = 0
async function capture() {
  frame += 1
  await page.screenshot({ path: resolve(frameDir, `${String(frame).padStart(2, '0')}.png`) })
}

await page.goto(`${baseURL}/login`)
await capture()
await page.locator('.auth-card .button--primary').click()
await page.waitForURL(/\/$/)
await page.locator('.chat-stage').waitFor()
await capture()

await page.locator('textarea').fill('机器人无法回到充电座，应该如何排查？')
await capture()
await page.locator('.send-button').click()
const answer = page.locator('.message--assistant').last()
await answer.locator('.source-button').waitFor({ timeout: 30_000 })
await capture()
await answer.locator('.source-button').click()
await page.locator('.source-drawer').waitFor()
await capture()

await page.screenshot({ path: resolve('../assets/robocare-chat.png'), fullPage: true })
await browser.close()
