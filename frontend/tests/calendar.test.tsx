import { test, expect, vi } from 'vitest'
import { render, screen, within, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Calendar } from '../src/calendar/Calendar'

test('четыре состояния, изменение итогов, смена дня, откат', async () => {
  const user = userEvent.setup()
  let reject!: () => void
  const pending = new Promise<Response>((resolve) => {
    reject = () => resolve(Response.json({ message: 'Ошибка' }, { status: 500 }))
  })
  const history = {
    habit: { id: 1, name: 'Шаги', starts_on: '2026-05-02' },
    completed_dates: ['2026-05-02'],
  }
  let writes = 0
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
    if (String(url).includes('/calendar?'))
      return Response.json({
        month: '2026-05',
        today: '2026-05-03',
        habits: [history],
      })
    if (String(url).includes('/habits/')) {
      writes++
      return pending
    }
    return Response.json(JSON.parse(String(init?.body)))
  })
  render(<Calendar selected="2026-05-03" today="2026-05-03" onSelect={() => {}} />)
  const toggle = await screen.findByRole('checkbox', { name: 'Шаги' })
  const table = within(screen.getByRole('group', { name: 'История привычки' }))
  for (const status of ['До начала', 'Выполнено', 'Нет отметки', 'Впереди']) {
    expect(table.getAllByLabelText(new RegExp(status)).length).toBeGreaterThan(0)
  }
  await user.click(toggle)
  expect(screen.getByRole('status').textContent).toContain('Сохраняем отметку')
  expect(screen.queryByText(/Всё выполнено/)).toBeNull()
  expect((screen.getByRole('progressbar') as HTMLProgressElement).value).toBe(0)
  expect((toggle as HTMLInputElement).disabled).toBe(true)
  await user.click(screen.getByRole('button', { name: /2 мая 2026/ }))
  await waitFor(() => expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(true))
  reject()
  await screen.findByText('Не удалось сохранить отметку')
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(true)
  await user.click(screen.getByRole('button', { name: /3 мая 2026/ }))
  await screen.findByText('0 из 1')
  expect(writes).toBe(1)
})
