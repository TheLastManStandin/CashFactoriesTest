import { test, expect } from './fixture'
import { mkdirSync } from 'node:fs'

test('SC-007 · фокус, переносы, ошибка и повтор с клавиатуры', async ({ page, restart }, info) => {
  const screenshots = process.env.CAPTURE_DEMO === '1'
  async function check(name: string) {
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    if (screenshots) {
      mkdirSync('../docs/screenshots', { recursive: true })
      await page.screenshot({
        path: '../docs/screenshots/' + name + '-' + info.project.name + '.png',
        fullPage: true,
      })
    }
  }
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const birth = page.getByLabel('Дата рождения')
  await expect(birth).toBeFocused()
  await check('profile')
  await birth.pressSequentially('15.06.2000')
  await page.keyboard.press('Tab')
  await page.keyboard.press('Space')
  await page.route(
    '**/api/v1/profile',
    (route) =>
      route.request().method() === 'PUT'
        ? route.fulfill({ status: 500, json: { code: 'failure', message: 'Сбой', field: null } })
        : route.continue(),
    { times: 1 },
  )
  await page.getByRole('button', { name: 'Сохранить' }).press('Enter')
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(birth).toHaveValue('15.06.2000')
  await page.getByRole('button', { name: 'Повторить' }).press('Enter')
  const april = page.getByRole('button', { name: /30 апреля 2026/ })
  const may = page.getByRole('button', { name: /1 мая 2026/ })
  await april.press('Enter')
  await april.press('ArrowRight')
  await expect(may).toBeFocused()
  await expect(april).toHaveAttribute('aria-pressed', 'true')
  await may.press('Enter')
  await expect(may).toHaveAttribute('aria-pressed', 'true')
  const add = page.getByRole('button', { name: 'Добавить привычку' })
  await add.press('Enter')
  await page.keyboard.press('Escape')
  await expect(add).toBeFocused()
  await add.press('Enter')
  const field = page.getByLabel('Название привычки')
  await field.fill('Прогулка')
  await field.press('Enter')
  const habit = page.getByRole('checkbox', { name: 'Прогулка' })
  await habit.press('Space')
  await expect(habit).toBeEnabled()
  await expect(habit).toBeChecked()
  await expect(page.locator('#feed article')).toHaveCount(4)
  const week = page.getByRole('group', {name:'Неделя'})
  const color = (selector: string) => page.locator(selector).evaluate(node => getComputedStyle(node).backgroundColor)
  await expect(week).toBeVisible()
  expect(await color('.calendar-head .dates')).toBe('rgb(255, 255, 255)')
  expect(await color('.calendar-banner')).toBe('rgb(23, 59, 61)')
  if (info.project.name === '360') {
    const header = await page.locator('header').boundingBox()
    expect(header!.height).toBeLessThanOrEqual(96)
    const row = await page.locator('header .topics').boundingBox()
    const link = await page.locator('header a[href="#feed"]').boundingBox()
    expect(Math.abs(row!.y+row!.height/2-link!.y-link!.height/2)).toBeLessThan(3)
  }
  await check('dashboard')
  await add.press('Enter')
  await field.fill('Ж'.repeat(90))
  await field.press('Enter')
  await expect(page.locator('label.habit').filter({ hasText: 'Ж'.repeat(90) })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.getByRole('button', { name: 'Настроить' }).press('Enter')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Настроить' })).toBeFocused()
})
