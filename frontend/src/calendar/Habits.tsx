import { useState, useRef, FormEvent } from 'react'
import { components } from '../api/types'
import { request } from '../api/client'
import { Dialog } from '../ui/Dialog'

export type History = components['schemas']['History']
type Habit = History['habit']
export const displayDate = (iso: string) =>
  new Date(iso + 'T00:00:00Z').toLocaleDateString('ru-RU', {
    timeZone: 'UTC',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })

function NewHabit({
  date,
  close,
  added,
}: {
  date: string
  close: () => void
  added: (item: Habit) => void
}) {
  const [name, setName] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const operation = useRef<{name: string; date: string; key: string} | null>(null)
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    if (!name.trim()) return setError('Введите название привычки')
    setBusy(true)
    try {
      const title = name.trim()
      if (operation.current?.name !== title || operation.current.date !== date) {
        operation.current = { name: title, date, key: crypto.randomUUID() }
      }
      const habit = await request<Habit>(
        '/habits', 'POST', { name: title, starts_on: date }, undefined, operation.current.key,
      )
      added(habit)
    } catch {
      setError('Не удалось добавить привычку')
      setBusy(false)
    }
  }
  return (
    <Dialog title="Добавить привычку" close={close}>
      <form className="stack" onSubmit={submit}>
        <label htmlFor="habit">Название привычки</label>
        <input
          id="habit"
          value={name}
          onChange={(event) => setName(event.target.value)}
          disabled={busy}
        />
        <p>Начало наблюдения · {displayDate(date)}</p>
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>
          {busy ? 'Сохраняем…' : 'Добавить'}
        </button>
      </form>
    </Dialog>
  )
}

export function Habits({
  date,
  today,
  items,
  days,
  refresh,
  confirmed,
}: {
  date: string
  today: string
  items: History[]
  days: string[]
  refresh: () => void
  confirmed: (id: number, date: string, value: boolean) => void
}) {
  const [show, open] = useState(false)
  const [habitId, choose] = useState(0)
  const [pending, setPending] = useState<Record<string, boolean>>({})
  const [failure, setFailure] = useState<{ id: number; date: string; done: boolean }>()
  const available = items.filter((row) => row.habit.starts_on <= date)
  const active = items.find((row) => row.habit.id === habitId) ?? items[0]
  function checked(row: History, day: string) {
    return row.completed_dates.includes(day)
  }
  const saving = available.some((row) => row.habit.id + '@' + date in pending)
  const done = available.filter((row) => checked(row, date)).length
  async function mark(id: number, day: string, value: boolean) {
    const key = id + '@' + day
    if (key in pending) return
    setPending((old) => ({ ...old, [key]: value }))
    setFailure(undefined)
    try {
      await request('/habits/' + id + '/days/' + day, 'PUT', { done: value })
      confirmed(id, day, value)
    } catch {
      setFailure({ id, date: day, done: value })
    } finally {
      setPending((old) => {
        const next = { ...old }
        delete next[key]
        return next
      })
    }
  }
  return (
    <section className="card stack habits">
      <div className="actions">
        <h2>Привычки</h2>
        <button onClick={() => open(true)}>Добавить привычку</button>
      </div>
      {show && (
        <NewHabit
          date={date}
          close={() => open(false)}
          added={(habit) => {
            choose(habit.id)
            open(false)
            refresh()
          }}
        />
      )}
      {available.length ? (
        <div className="stack">
          <progress aria-label="Выполнение привычек" max={available.length} value={done} />
          <p role="status">
            {done} из {available.length}
            {saving ? ' · Сохраняем отметку…' : done === available.length ? ' · Всё выполнено' : ''}
          </p>
        </div>
      ) : (
        <p>Добавьте первую привычку</p>
      )}
      {date > today && <p>Отметить выполнение можно, когда этот день наступит</p>}
      {available.map((row) => (
        <label className="habit" key={row.habit.id}>
          <input
            type="checkbox"
            checked={checked(row, date)}
            disabled={date > today || row.habit.id + '@' + date in pending}
            onChange={(event) => mark(row.habit.id, date, event.target.checked)}
          />
          {row.habit.name}
        </label>
      ))}
      {failure && (
        <div role="alert">
          <p>Не удалось сохранить отметку</p>
          <button onClick={() => mark(failure.id, failure.date, failure.done)}>Повторить</button>
        </div>
      )}
      {active && (
        <details>
          <summary>История</summary>
          <fieldset className="stack">
            <legend>История привычки</legend>
            <select
              aria-label="Привычка"
              value={active.habit.id}
              onChange={(event) => choose(Number(event.target.value))}
            >
              {items.map(({ habit }) => (
                <option key={habit.id} value={habit.id}>
                  {habit.name}
                </option>
              ))}
            </select>
            <div className="dates history">
              {days.map((day) => {
                const state =
                  day < active.habit.starts_on
                    ? 'До начала'
                    : checked(active, day)
                      ? 'Выполнено'
                      : day > today
                        ? 'Впереди'
                        : 'Нет отметки'
                const icon = { 'До начала': '—', Выполнено: '✓', 'Нет отметки': '○', Впереди: '·' }[
                  state
                ]
                return (
                  <span key={day} aria-label={displayDate(day) + ' · ' + state}>
                    {Number(day.slice(-2))} {icon}
                  </span>
                )
              })}
            </div>
            <p>✓ Выполнено · ○ Нет отметки · — До начала · · Впереди</p>
          </fieldset>
        </details>
      )}
    </section>
  )
}
