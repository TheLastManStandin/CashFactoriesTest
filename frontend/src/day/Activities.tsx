import { useEffect, useState } from 'react'
import { request } from '../api/client'
import { components } from '../api/types'
import { displayDate } from '../calendar/Habits'

type Day = components['schemas']['Day']
type Action = 'roll' | 'tarot'

export function Activities({ date }: { date: string }) {
  const [day, save] = useState<Day>()
  const [busy, wait] = useState<Action>()
  const [failure, fail] = useState('')
  const [attempt, retry] = useState(0)
  const path = '/days/' + date
  useEffect(() => {
    const controller = new AbortController()
    request<Day>(path, 'GET', undefined, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) {
          save(result)
          fail('')
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) fail('Не удалось загрузить развлечения')
      })
    return () => controller.abort()
  }, [path, attempt])
  async function act(action: Action) {
    if (busy) return
    wait(action)
    fail('')
    try {
      save(await request<Day>(path + '/' + action, action === 'roll' ? 'POST' : 'PUT'))
    } catch {
      try {
        const confirmed = await request<Day>(path)
        save(confirmed)
        fail('Ответ потерян. Показан последний сохранённый результат.')
      } catch {
        fail('Не удалось проверить результат. Перечитайте данные дня.')
      }
    } finally {
      wait(undefined)
    }
  }
  const note = <p className="badge">Развлечение · {displayDate(date)}</p>
  return (
    <section className="stack activities" id="activities" tabIndex={-1}>
      <h2>Развлечения</h2>
      {failure && (
        <p role="alert">
          {failure} <button onClick={() => retry((i) => i + 1)}>Перечитать</button>
        </p>
      )}
      {!day && !failure && <p role="status">Загружаем развлечения…</p>}
      {day && (
        <>
          <article className="card stack">
            {note}
            <h3>Установка дня</h3>
            <p>{day.affirmation}</p>
          </article>
          <article className="card stack">
            {note}
            <h3>Гороскоп · {day.zodiac}</h3>
            <p>{day.horoscope}</p>
          </article>
          <article className="card stack">
            {note}
            <h3>Карта Таро</h3>
            <p>Одна карта на день</p>
            <div role="status">
              {day.card ? (
                <>
                  <strong>{day.card.name}</strong>
                  <p>{day.card.meaning}</p>
                </>
              ) : (
                <div className="card-back" aria-label="Рубашка карты">
                  ✧
                </div>
              )}
            </div>
            {!day.card && (
              <button disabled={!!busy} onClick={() => act('tarot')}>
                {busy === 'tarot' ? 'Выбираем…' : 'Вытянуть карту'}
              </button>
            )}
          </article>
          <article className="card stack">
            {note}
            <h3>Кубик</h3>
            <p>Можно бросать снова. Сохраним последний результат</p>
            <output>{day.roll && 'Выпало · ' + day.roll}</output>
            <button disabled={!!busy} onClick={() => act('roll')}>
              {busy === 'roll' ? 'Бросаем…' : day.roll ? 'Бросить ещё' : 'Бросить кубик'}
            </button>
          </article>
        </>
      )}
    </section>
  )
}
