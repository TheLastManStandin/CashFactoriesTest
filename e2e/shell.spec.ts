import { test, expect } from '@playwright/test'
test('Оболочка', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'День', level: 1 })).toBeVisible()
})
