import { test, expect, vi } from 'vitest'
import { request } from '../src/api/client'

test('204, 202, Problem и отмена устаревшего чтения', async () => {
  const fetcher = vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(
      Response.json({ code: 'invalid', message: 'Ошибка', field: 'birth_date' }, { status: 422 }),
    )
    .mockResolvedValueOnce(Response.json({}))
  expect(await request('/profile')).toBeUndefined()
  expect(fetcher.mock.calls[0][1]?.headers).toHaveProperty('X-Timezone')
  await expect(request('/profile')).rejects.toThrow('Ошибка')
  const controller = new AbortController()
  const pending = request('/profile', 'GET', undefined, controller.signal)
  controller.abort()
  await expect(pending).rejects.toMatchObject({ name: 'AbortError' })
})

test('INF-03: обновление принято без тела ответа', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(new Response(null, { status: 202 }))
  await expect(request('/feed/refresh', 'POST')).resolves.toBeUndefined()
})
