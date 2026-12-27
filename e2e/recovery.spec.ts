import { test, expect } from './fixture'
import type { Page } from '@playwright/test'

const api = (page: Page, path: string) => new URL('/api/v1/' + path, page.url()).href

async function start(page: Page) {
  await page.getByLabel('Дата рождения').fill('15.06.2000')
  await page.getByRole('button', { name: 'Сохранить' }).click()
  await expect(page.locator('#feed article')).toHaveCount(4, { timeout: 16000 })
}

async function editAndCancel(page: Page) {
  await page.getByRole('button', { name: 'Профиль' }).click()
  await page.getByRole('button', { name: 'Отмена' }).click()
}

function gate() {
  let release!: () => void
  const ready = new Promise<void>((resolve) => { release = resolve })
  return { ready, release }
}

test('CAL-09 · смена экрана во время первой записи даты', async ({ page, restart }) => {
  await start(page)
  const first = gate()
  const entered = gate()
  const writes: string[] = []
  await page.route('**/api/v1/selection', async (route) => {
    const { date } = route.request().postDataJSON()
    if (date === '2026-04-29') {
      entered.release()
      await first.ready
    }
    const result = await route.fetch()
    writes.push(date)
    await route.fulfill({ response: result })
  })
  const day = (n: number) => page.getByRole('button', { name: new RegExp(n + ' апреля 2026') })
  await day(29).click()
  await entered.ready
  await editAndCancel(page)
  await day(30).click()
  await expect(day(30)).toHaveAttribute('aria-pressed', 'true')
  first.release()
  await expect.poll(() => writes.length).toBe(2)
  expect(writes).toEqual(['2026-04-29', '2026-04-30'])
  const profile = await page.request.get(api(page,'profile'),{headers:{'X-Timezone':'Europe/Moscow'}})
  expect((await profile.json()).selected_date).toBe('2026-04-30')
  await restart()
  await expect(day(30)).toHaveAttribute('aria-pressed','true')
})

test('RST-04 · отложенный лайк, смена экрана и сброс', async ({page,restart})=>{
  await start(page)
  const patch = gate()
  const started = gate()
  await page.route('**/api/v1/articles/*/state', async route=>{
    started.release()
    await patch.ready
    await route.continue()
  },{times:1})
  const first=await page.locator('#feed article').first().getAttribute('id')
  const like=page.locator('#'+first).getByRole('button',{name:'Интересно',exact:true})
  await like.click()
  await started.ready
  await editAndCancel(page)
  await page.getByRole('button',{name:'Настроить'}).click()
  const reset=page.getByRole('button',{name:'Сбросить подборку'})
  try {
    await expect(reset).toBeDisabled({timeout:1500})
  } finally { patch.release() }
  await expect(reset).toBeEnabled()
  await reset.click()
  await page.getByRole('button',{name:'Сбросить',exact:true}).click()
  await expect(page.getByText('Подборка сброшена')).toBeVisible()
  const active=async()=> (await (await page.request.get(api(page,'adaptation'))).json()).active
  expect(await active()).toEqual([])
  await restart()
  await expect(like).toHaveAttribute('aria-pressed','false')
  expect(await active()).toEqual([])
})

test('CAL-11 · ответ создания потерян после 201, повтор и перезапуск',async({page,restart})=>{
  await start(page)
  const add=page.getByRole('button',{name:'Добавить привычку'})
  await add.click()
  const input=page.getByLabel('Название привычки')
  await input.fill('Шаги')
  let created=0
  await page.route('**/api/v1/habits',async route=>{
    const response=await route.fetch()
    expect(response.status()).toBe(201)
    created=(await response.json()).id
    await route.abort()
  },{times:1})
  await input.press('Enter')
  await expect(page.getByRole('alert')).toBeVisible()
  await input.press('Enter')
  const habit=page.getByRole('checkbox',{name:'Шаги'})
  await expect(habit).toHaveCount(1)
  await restart()
  await expect(habit).toHaveCount(1)
  const month=await page.request.get(api(page,'calendar?month=2026-05'),{headers:{'X-Timezone':'UTC'}})
  expect((await month.json()).habits.map((row:{habit:{id:number}})=>row.habit.id)).toEqual([created])
  await add.click()
  await input.fill('Шаги')
  await input.press('Enter')
  await expect(habit).toHaveCount(2)
})

test('UI-05 · последняя отметка ожидает подтверждения, ошибка и повтор', async({page,restart})=>{
  await start(page)
  await page.getByRole('button',{name:'Добавить привычку'}).click()
  await page.getByLabel('Название привычки').fill('Шаги')
  await page.getByLabel('Название привычки').press('Enter')
  const habit=page.getByRole('checkbox',{name:'Шаги'})
  const hold=gate()
  await page.route('**/api/v1/habits/*/days/*', async route=>{
    await hold.ready
    await route.fulfill({status:500,json:{code:'write',field:null,message:'Ошибка'}})
  },{times:1})
  await habit.click()
  try {
    await expect(habit).toBeDisabled()
    await expect(page.getByText(/Всё выполнено/)).toHaveCount(0)
    await expect(page.getByText(/Сохраняем отметку/)).toBeVisible()
  } finally {hold.release()}
  await expect(page.getByText('Не удалось сохранить отметку')).toBeVisible()
  await expect(habit).not.toBeChecked()
  await page.getByRole('button',{name:'Повторить'}).click()
  await expect(page.getByText(/Всё выполнено/)).toBeVisible()
})

test('DAY-06 · после сохранения профиля обновляется гороскоп открытой даты',async({page,restart})=>{
  await start(page)
  const sign=page.getByRole('heading',{name:/Гороскоп ·/})
  await expect(sign).toHaveText('Гороскоп · Близнецы')
  const yesterday=page.getByRole('button',{name:/30 апреля 2026/})
  await yesterday.click()
  await page.getByRole('button',{name:'Профиль'}).click()
  await page.getByLabel('Дата рождения').fill('21.03.2000')
  await page.getByRole('button',{name:'Сохранить'}).click()
  await expect(page.locator('header small')).toContainText('Овен')
  await expect(sign).toHaveText('Гороскоп · Овен')
  await expect(yesterday).toHaveAttribute('aria-pressed','true')
})

test('RSS-09 · из полностью скрытой ленты можно восстановить статью',async({page,restart})=>{
  await start(page)
  const entries = page.locator('#feed article')
  for (let count = 4; count; count--) {
    await entries.first().getByRole('button',{name:'Скрыть'}).click()
    await expect(entries).toHaveCount(count-1)
  }
  await expect(page.getByText('Все новости скрыты')).toBeVisible()
  await page.getByRole('button',{name:'Открыть скрытые'}).click()
  const modal=page.getByRole('dialog')
  await expect(modal.locator('article')).toHaveCount(4)
  const first=modal.locator('article').first()
  const title=await first.getByRole('heading').innerText()
  await first.getByRole('button',{name:'Вернуть'}).click()
  await expect(modal.locator('article')).toHaveCount(3)
  await page.keyboard.press('Escape')
  await expect(entries).toHaveCount(1)
  await expect(entries.getByRole('heading')).toHaveText(title)
})

test('RST-04 · устаревшие GET до сброса не возвращают оценку ни в ленту, ни в историю',async({page,restart})=>{
  await start(page)
  const first=await page.locator('#feed article').first().getAttribute('id')
  const like=page.locator('#'+first).getByRole('button',{name:'Интересно',exact:true})
  await like.click()
  await expect(like).toHaveAttribute('aria-pressed','true')
  const hold=gate()
  const stale=gate()
  await page.route('**/api/v1/feed',async route=>{
    const old=await route.fetch()
    stale.release()
    await hold.ready
    await route.fulfill({response:old}).catch(()=>{})
  },{times:1})
  await page.getByRole('button',{name:'Обновить',exact:true}).click()
  await stale.ready
  await page.getByRole('button',{name:'Настроить'}).click()
  await page.getByRole('button',{name:'Сбросить подборку'}).click()
  await page.getByRole('button',{name:'Сбросить',exact:true}).click()
  await expect(page.getByText('Подборка сброшена')).toBeVisible()
  await expect(like).toHaveAttribute('aria-pressed','false')
  hold.release()
  await page.getByRole('button',{name:'Настроить'}).click()
  await expect(page.getByText('Пока нет действий')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(like).toHaveAttribute('aria-pressed','false')
})
