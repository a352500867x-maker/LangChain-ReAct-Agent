import { expect, test } from '@playwright/test'

test('login page exposes the product identity and demo account', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByText('让每一次故障')).toBeVisible()
  await expect(page.locator('input[type="email"]')).toHaveValue('demo@robocare.ai')
  await expect(page.getByRole('button', { name: '进入服务台' })).toBeVisible()
})
