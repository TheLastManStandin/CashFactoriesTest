import { test, expect } from './fixture'

test('SC-002 · граница месяца, клавиатура и перезапуск', async ({ page, restart }) => {
  await page.getByLabel('Дата рождения').fill('15.06.2000')
  await page.getByRole('button', { name: 'Сохранить' }).press('Enter')
  const april = page.getByRole('button', { name: /30 апреля 2026/ })
  const may = page.getByRole('button', { name: /1 мая 2026/ })
  await april.press('Enter')
  await page.getByRole('button', { name: 'Добавить привычку' }).press('Enter')
  const name = page.getByLabel('Название привычки')
  await name.fill('   ')
  await name.press('Enter')
  await expect(page.getByText('Введите название привычки')).toBeVisible()
  await name.fill('Чтение')
  await name.press('Enter')
  const task = page.getByRole('checkbox', { name: 'Чтение' })
  const done = page.getByText('1 из 1 · Всё выполнено')
  await task.press('Space')
  await expect(done).toBeVisible()
  await expect(task).toBeEnabled()
  await may.press('Enter')
  await expect(page.getByText('0 из 1')).toBeVisible()
  await expect(task).not.toBeChecked()
  await expect
    .poll(async () =>
      page.evaluate(async () => {
        const r = await fetch('/api/v1/profile', { headers: { 'X-Timezone': 'Europe/Moscow' } })
        return (await r.json()).selected_date
      }),
    )
    .toBe('2026-05-01')
  await page.reload()
  await expect(may).toHaveAttribute('aria-pressed', 'true')
  await restart()
  await expect(may).toHaveAttribute('aria-pressed', 'true')
  await expect(task).not.toBeChecked()
  await april.press('Enter')
  await expect(task).toBeChecked()
  await expect(done).toBeVisible()
  await page.getByRole('button', { name: 'Месяц' }).press('Enter')
  await expect(page.getByRole('group', { name: 'Месяц' }).getByRole('button')).toHaveCount(30)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
