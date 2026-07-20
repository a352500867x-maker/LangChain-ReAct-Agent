import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

test.skip(process.env.E2E_FULL_STACK !== '1', 'requires the Docker Compose stack')

async function login(page: Page, email: string, password: string) {
  await page.goto('/login')
  await page.locator('input[type="email"]').fill(email)
  await page.locator('input[type="password"]').fill(password)
  await page.locator('.auth-card .button--primary').click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.locator('.chat-stage')).toBeVisible()
}

test('user can chat continuously, inspect citations and generate a report', async ({ page }) => {
  await login(page, 'demo@robocare.ai', 'Demo123!')

  await page.locator('textarea').fill('边刷应该多久清理一次？')
  await page.locator('.send-button').click()
  const firstAnswer = page.locator('.message--assistant').last()
  await expect(firstAnswer.locator('.source-button')).toBeVisible({ timeout: 30_000 })
  await firstAnswer.locator('.source-button').click()
  await expect(page.locator('.source-drawer')).toBeVisible()
  await expect(page.locator('.source-card')).not.toHaveCount(0)
  await page.locator('.source-drawer .icon-button').click()
  await firstAnswer.getByTitle('有帮助').click()
  await expect(firstAnswer).toContainText('感谢反馈')

  await page.locator('textarea').fill('请生成我最近一个月的清扫统计报告')
  await page.locator('.send-button').click()
  await expect(page.locator('.trace-list')).toContainText('读取设备月度数据', { timeout: 30_000 })
  await expect(page.locator('.message--assistant').last()).not.toContainText('正在组织回答', {
    timeout: 30_000,
  })
})

test('admin can upload, wait for indexing, ask again and remove the document', async ({ page }) => {
  await login(page, 'admin@robocare.ai', 'Admin123!')
  await page.goto('/admin')
  await expect(page.locator('.admin-main')).toBeVisible()

  const suffix = Date.now()
  const filename = `playwright-${suffix}.md`
  const keyword = `E2E专用词${suffix}`
  await page.locator('input[type="file"]').setInputFiles({
    name: filename,
    mimeType: 'text/markdown',
    buffer: Buffer.from(`# E2E 验收资料\n\n${keyword} 的维护周期是每 14 天一次。`, 'utf-8'),
  })
  await expect(page.locator('.success-note')).toBeVisible()

  const row = page.locator('.table-row', { hasText: filename })
  await expect.poll(async () => {
    await page.reload()
    return row.locator('.status--ready').count()
  }, { timeout: 45_000 }).toBe(1)

  await page.goto('/')
  await page.locator('textarea').fill(`${keyword} 多久维护一次？`)
  await page.locator('.send-button').click()
  await expect(page.locator('.message--assistant').last().locator('.source-button')).toBeVisible({ timeout: 30_000 })

  await page.goto('/admin')
  page.once('dialog', (dialog) => dialog.accept())
  await page.locator('.table-row', { hasText: filename }).locator('.danger-link').click()
  await expect(page.locator('.table-row', { hasText: filename })).toHaveCount(0)
})
