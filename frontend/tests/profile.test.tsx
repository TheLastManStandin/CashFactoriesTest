import { test, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from '../src/App'

test('первый запуск, ошибки, повтор и редактирование', async () => {
  const user = userEvent.setup()
  const profile = {
    birth_date: '2000-06-15',
    age: 25,
    zodiac: 'Близнецы',
    interest_ids: ['space'],
    today: '2026-05-01',
    selected_date: '2026-05-01',
  }
  let attempts = 0
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
    if (String(url).endsWith('/interests')) return Response.json([{ id: 'space', label: 'Космос' }])
    if (String(url).endsWith('/feed')) return Response.json({ sources: [], items: [] })
    if (String(url).includes('/calendar?'))
      return Response.json({ today: profile.today, month: '2026-05', habits: [] })
    if (init?.method === 'GET') return new Response(null, { status: 204 })
    if (++attempts === 1) throw Error()
    expect(JSON.parse(String(init?.body)).interest_ids).toEqual(['space'])
    return Response.json(profile)
  })
  render(<App />)
  const date = await screen.findByLabelText('Дата рождения')
  const submit = () => user.click(screen.getByRole('button', { name: /Сохранить|Повторить/ }))
  for (const [value, message] of [
    ['', 'Введите дату рождения'],
    ['31.04.2000', 'Такой даты нет'],
    ['01.01.9999', 'Дата рождения не может быть в будущем'],
  ]) {
    fireEvent.change(date, { target: { value } })
    await submit()
    expect(screen.getByRole('alert').textContent).toContain(message)
  }
  fireEvent.change(date, { target: { value: '15.06.2000' } })
  await user.click(screen.getByText('Космос'))
  await submit()
  expect((date as HTMLInputElement).value).toBe('15.06.2000')
  await submit()
  await user.click(await screen.findByRole('button', { name: 'Профиль' }))
  expect((screen.getByLabelText('Дата рождения') as HTMLInputElement).value).toBe('15.06.2000')
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(true)
})
