import { test, expect } from './fixture'

test('SC-001 и PR-10 · профиль после перезапуска и потери ответа', async ({ page, restart }) => {
  const date = page.getByLabel('Дата рождения')
  const submit = page.getByRole('button', { name: 'Сохранить' })
  const edit = page.getByRole('button', { name: 'Профиль' })
  await expect(date).toBeFocused()
  for (const [value, message] of [
    ['31.04.2000', 'Такой даты нет'],
    ['02.05.2026', 'Дата рождения не может быть в будущем'],
  ]) {
    await date.fill(value)
    await submit.click()
    await expect(page.getByRole('alert')).toHaveText(message)
  }
  await date.fill('15.06.2000')
  await submit.click()
  await expect(page.getByText('25 лет · Близнецы')).toBeVisible()
  await edit.click()
  await page.getByRole('checkbox', { name: /Космос/ }).click()
  await submit.click()
  await expect(edit).toBeVisible()
  await restart()
  await expect(edit).toBeVisible()
  await expect(date).toHaveCount(0)
  await edit.click()
  await expect(date).toHaveValue('15.06.2000')
  await expect(page.getByRole('checkbox', { name: /Космос/ })).toBeChecked()
  await page.getByRole('checkbox', { name: /Космос/ }).click()
  await page.getByRole('checkbox', { name: /Спорт/ }).click()
  let writes = 0
  let release!: () => void
  const gate = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/v1/profile', async (route) => {
    if (route.request().method() !== 'PUT') return route.continue()
    writes++
    const result = await route.fetch()
    expect(result.status()).toBe(200)
    await gate
    await route.abort()
  })
  await date.press('Enter')
  await expect(page.getByText('Сохраняем…')).toBeVisible()
  await page.keyboard.press('Enter')
  release()
  await expect(edit).toBeVisible()
  expect(writes).toBe(1)
  await expect(page.getByText('Спорт', { exact: true })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
