import { CalendarDays } from 'lucide-react'
import { useState, useRef, FormEvent } from 'react'
import { components } from '../api/types'
import { request } from '../api/client'
type Schema = components['schemas']
export type Profile = Schema['Profile']
export type Interest = Schema['Interest']

function parseDate(value: string) {
  const [day, month, year] = value.split('.')
  const iso = [year, month, day].join('-')
  const date = new Date(iso + 'T00:00:00Z')
  if (
    !/^\d{2}\.\d{2}\.\d{4}$/.test(value) ||
    year === '0000' ||
    !Number.isFinite(date.valueOf()) ||
    date.toISOString().slice(0, 10) !== iso
  )
    return
  return iso
}

export function ProfileForm({
  initial,
  interests,
  saved,
  cancel,
}: {
  initial?: Profile
  interests: Interest[]
  saved: (p: Profile) => void
  cancel: () => void
}) {
  const [date, setDate] = useState(initial?.birth_date.split('-').reverse().join('.') ?? '')
  const [ids, setIds] = useState(initial?.interest_ids ?? [])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [retry, setRetry] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    const birth = parseDate(date)
    const today = new Intl.DateTimeFormat('sv-SE').format(new Date())
    if (!birth || birth > today) {
      setError(
        !date
          ? 'Введите дату рождения'
          : !birth
            ? 'Такой даты нет'
            : 'Дата рождения не может быть в будущем',
      )
      input.current?.focus()
      return
    }
    setBusy(true)
    setError('')
    try {
      saved(await request<Profile>('/profile', 'PUT', { birth_date: birth, interest_ids: ids }))
    } catch {
      // Ответ на PUT мог потеряться уже после фиксации транзакции.
      const current = await request<Profile | undefined>('/profile').catch(() => undefined)
      if (
        current &&
        current.birth_date === birth &&
        current.interest_ids.length === ids.length &&
        ids.every((id) => current.interest_ids.includes(id))
      ) {
        saved(current)
        return
      }
      setRetry(true)
      setError('Не удалось сохранить профиль. Попробуйте ещё раз.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card stack setup" onSubmit={submit}>
      <h2>
        {!initial && <CalendarDays aria-hidden="true" />}
        {initial ? 'Редактировать профиль' : 'Знакомство'}
      </h2>
      <p>По дате рождения рассчитаем возраст и знак зодиака. Интересы помогут выбрать новости.</p>
      <div className="stack">
        <label htmlFor="birth">Дата рождения</label>
        <input
          ref={input}
          id="birth"
          autoFocus
          autoComplete="bday"
          placeholder="ДД.ММ.ГГГГ"
          value={date}
          disabled={busy}
          aria-required="true"
          aria-invalid={!!error && !retry}
          aria-describedby="feedback"
          onChange={(event) => {
            setDate(event.target.value)
            setError('')
            setRetry(false)
          }}
        />
      </div>
      <fieldset disabled={busy}>
        <legend>Интересы</legend>
        <p>Пока нет интересов и действий, сначала покажем самые свежие новости</p>
        <div className="choices">
          {interests.map(({ id, label }) => (
            <label key={id}>
              <input
                type="checkbox"
                checked={ids.includes(id)}
                onChange={(event) =>
                  setIds(event.target.checked ? [...ids, id] : ids.filter((x) => x !== id))
                }
              />
              <span>{label}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div id="feedback" role="alert">
        {error}
      </div>
      <div className="actions">
        {initial && (
          <button type="button" disabled={busy} onClick={cancel}>
            Отмена
          </button>
        )}
        <button className="primary" disabled={busy}>
          {busy ? 'Сохраняем…' : retry ? 'Повторить' : 'Сохранить'}
        </button>
      </div>
    </form>
  )
}
