import { test, expect } from './fixture'

test('SC-003 · загрузка, сохранённый снимок, пустая лента и восстановление', async ({
  page,
  restart,
}) => {
  const original = await page.request.get(new URL('/api/v1/feed', page.url()).href)
  const feed = await original.json()
  expect(feed.demo).toBe(true)
  expect(feed.items).toHaveLength(4)
  const broken = feed.sources.map((s: any) => ({ ...s, status: 'error', error: 'timeout' }))
  let snapshot = { ...feed, items: [], refreshing: true, empty_reason: 'loading' }
  await page.route('**/api/v1/feed', (route) => route.fulfill({ json: snapshot }))
  await page.route('**/api/v1/feed/refresh', (route) => route.fulfill({ status: 202 }))
  await page.getByLabel('Дата рождения').fill('15.06.2000')
  await page.getByRole('button', { name: 'Сохранить' }).click()
  await expect(page.getByText('Загружаем новости…')).toBeVisible()
  snapshot = { ...feed, sources: [broken[0], feed.sources[1]] }
  await expect(page.getByText(/Сохранённая копия/)).toBeVisible()
  await expect(page.getByText('Демонстрационные данные')).toBeVisible()
  await expect(page.locator('article a')).toHaveCount(4)
  snapshot = { ...feed, sources: broken, items: [], empty_reason: 'unavailable' }
  await page.getByRole('button', { name: 'Повторить' }).click()
  await expect(page.getByText('Не удалось загрузить новости')).toBeVisible()
  snapshot = {
    ...feed,
    items: [],
    empty_reason: 'no_items',
    mode: 'semantic',
    sources: feed.sources.map((s: any) => ({ ...s, status: 'empty' })),
  }
  await page.getByRole('button', { name: 'Повторить' }).click()
  await expect(page.getByText('Пока нет публикаций')).toBeVisible()
  await expect(page.getByText('По смыслу',{exact:true})).toBeVisible()
  for(const source of feed.sources) {
    await expect(page.locator('#feed time[datetime="'+source.last_success_at+'"]')).toHaveCount(
      feed.sources.filter((s:any)=>s.last_success_at===source.last_success_at).length
    )
  }
  snapshot = feed
  await page.getByRole('button', { name: 'Обновить' }).click()
  await expect(page.locator('article a')).toHaveCount(4)
})
