import { Activities } from '../day/Activities'
import { useEffect, useRef, useState } from 'react'
import { request } from '../api/client'
import { components } from '../api/types'
import { Habits, displayDate } from './Habits'

type Month = components['schemas']['Calendar']
const dayMs = 86400000
function shift(iso: string, days: number) {
  return new Date(Date.parse(iso) + days * dayMs).toISOString().slice(0, 10)
}
const monday = (iso: string) => (new Date(iso).getUTCDay() + 6) % 7
const fmt = new Intl.DateTimeFormat('ru-RU', { year: 'numeric', month: 'long', timeZone: 'UTC' })

export function Calendar({
  selected,
  zodiac,
  today,
  onSelect,
}: {
  selected: string
  zodiac?: string
  today: string
  onSelect: (day: string) => void
}) {
  const target = useRef<string | undefined>(undefined)
  const [cursor, focus] = useState(selected)
  useEffect(() => {
    if (target.current) {
      document.getElementById('date-' + target.current)?.focus()
      target.current = undefined
    }
  }, [cursor])
  function navigate(event: React.KeyboardEvent, iso: string) {
    const arrows: Record<string, number> = {
      ArrowLeft: -1,
      ArrowRight: 1,
      ArrowUp: -7,
      ArrowDown: 7,
    }
    if (!(event.key in arrows)) return
    event.preventDefault()
    const next = shift(iso, arrows[event.key])
    if (!/^\d{4}-/.test(next) || next.startsWith('0000-')) return
    target.current = next
    focus(next)
    if (expanded) setView(next.slice(0, 7))
  }
  const [day, setDay] = useState(selected)
  const [expanded, expand] = useState(false)
  const [view, setView] = useState(selected.slice(0, 7))
  const [cache, setCache] = useState<Record<string, Month>>({})
  const [failed, fail] = useState(false)
  const [version, update] = useState(0)
  const [writeError, report] = useState('')
  const queue = useRef(Promise.resolve())
  const confirmed = useRef(selected)
  const latest = useRef(0)
  const month = expanded ? view : day.slice(0, 7)
  const first = month + '-01'
  const length = new Date(
    Date.UTC(Number(month.slice(0, 4)), Number(month.slice(5)), 0),
  ).getUTCDate()
  const dates = Array.from({ length }, (_, i) => shift(first, i))
  const start = shift(cursor, -monday(cursor))
  const week = Array.from({ length: 7 }, (_, i) => shift(start, i))
  const months = expanded ? month : [...new Set(week.map((d) => d.slice(0, 7)))].join(',')
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    fail(false)
    Promise.all(
      months
        .split(',')
        .map((key) => request<Month>('/calendar?month=' + key, 'GET', undefined, signal)),
    )
      .then((items) => {
        if (!signal.aborted)
          setCache((old) => ({
            ...old,
            ...Object.fromEntries(items.map((item) => [item.month, item])),
          }))
      })
      .catch(() => {
        if (!signal.aborted) fail(true)
      })
    return () => controller.abort()
  }, [months, version])

  function select(next: string) {
    const sequence = ++latest.current
    focus(next)
    setDay(next)
    setView(next.slice(0, 7))
    report('')
    queue.current = queue.current.then(async () => {
      try {
        await request('/selection', 'PUT', { date: next })
        confirmed.current = next
        if (sequence === latest.current) onSelect(next)
      } catch {
        if (sequence !== latest.current) return
        setDay(confirmed.current)
        setView(confirmed.current.slice(0, 7))
        onSelect(confirmed.current)
        report('Не удалось сохранить выбранную дату')
      }
    })
  }
  function move(direction: number) {
    const anchor = new Date(first + 'T00:00:00Z')
    if (!expanded) {
      select(shift(day, 7 * direction))
      return
    }
    anchor.setUTCMonth(anchor.getUTCMonth() + direction)
    if (anchor.getUTCFullYear() > 0 && anchor.getUTCFullYear() < 10000)
      setView(anchor.toISOString().slice(0, 7))
  }
  const current = cache[day.slice(0, 7)]
  const localToday = current?.today ?? today
  return (
    <section className="stack calendar" aria-label="Календарь и привычки">
      <div className="stack calendar-period">
        <div className="card stack calendar-head">
          <div className="calendar-banner stack">
            <h2>{displayDate(day)}</h2>
            <div className="actions">
              <button aria-label="Назад" onClick={() => move(-1)}>
                ‹
              </button>
              <button
                aria-expanded={expanded}
                onClick={() => {
                  focus(day)
                  setView(day.slice(0, 7))
                  expand(!expanded)
                }}
              >
                {expanded ? fmt.format(new Date(first)) : 'Месяц'}
              </button>
              <button aria-label="Вперёд" onClick={() => move(1)}>
                ›
              </button>
              <button
                onClick={() => {
                  select(localToday)
                  expand(false)
                }}
              >
                Сегодня
              </button>
            </div>
          </div>
          <div className="dates" role="group" aria-label={expanded ? 'Месяц' : 'Неделя'}>
            {['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'].map((label) => (
              <small key={label}>{label}</small>
            ))}
            {expanded && Array.from({ length: monday(first) }, (_, i) => <span key={i} />)}
            {(expanded ? dates : week).map((iso) => (
              <button
                key={iso}
                id={'date-' + iso}
                tabIndex={
                  iso === cursor || (expanded && iso === first && !cursor.startsWith(view)) ? 0 : -1
                }
                onKeyDown={(event) => navigate(event, iso)}
                aria-pressed={iso === day}
                aria-current={iso === localToday ? 'date' : undefined}
                aria-label={displayDate(iso) + (iso === localToday ? ', сегодня' : '')}
                onClick={() => select(iso)}
              >
                {Number(iso.slice(8))}
                {!expanded && iso.slice(0, 7) !== month && (
                  <small>
                    {new Date(iso).toLocaleDateString('ru', { month: 'short', timeZone: 'UTC' })}
                  </small>
                )}
              </button>
            ))}
          </div>
        </div>
        {writeError && <p role="alert">{writeError}</p>}
        {failed ? (
          <div role="alert">
            Не удалось загрузить календарь{' '}
            <button onClick={() => update((v) => v + 1)}>Повторить</button>
          </div>
        ) : current ? (
          <Habits
            date={day}
            today={localToday}
            items={current.habits}
            days={Array.from(
              { length: new Date(Date.UTC(+day.slice(0, 4), +day.slice(5, 7), 0)).getUTCDate() },
              (_, i) => shift(day.slice(0, 7) + '-01', i),
            )}
            confirmed={(id, date, value) => {
              const key = date.slice(0, 7)
              setCache((previous) => {
                const state = previous[key]
                if (!state) return previous
                const habits = state.habits.map((row) => {
                  if (row.habit.id !== id) return row
                  const days = new Set(row.completed_dates)
                  if (value) days.add(date)
                  else days.delete(date)
                  return { ...row, completed_dates: [...days].sort() }
                })
                return { ...previous, [key]: { ...state, habits } }
              })
              update((v) => v + 1)
            }}
            refresh={() => update((v) => v + 1)}
          />
        ) : (
          <p role="status">Загружаем привычки…</p>
        )}
      </div>
      <Activities key={day + '@' + zodiac} date={day} />
    </section>
  )
}
