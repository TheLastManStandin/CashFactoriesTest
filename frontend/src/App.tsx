import { CalendarDays, UserRound } from 'lucide-react'
import { Feed } from './feed/Feed'
import { Calendar } from './calendar/Calendar'
import { useEffect, useState } from 'react'
import { request } from './api/client'
import { ProfileForm, Profile, Interest } from './profile/ProfileForm'

const years = new Intl.PluralRules('ru')
function ageLabel(age: number) {
  const form = years.select(age)
  return age + ' ' + (form === 'one' ? 'год' : form === 'few' ? 'года' : 'лет')
}

export default function App() {
  const [profile, setProfile] = useState<Profile>()
  const [catalog, setCatalog] = useState<Interest[]>()
  const [editing, edit] = useState(false)
  const [failed, fail] = useState(false)
  const [attempt, reload] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    Promise.all([
      request<Profile | undefined>('/profile', 'GET', undefined, signal),
      request<Interest[]>('/interests', 'GET', undefined, signal),
    ])
      .then(([current, items]) => {
        if (signal.aborted) return
        setProfile(current)
        setCatalog(items)
      })
      .catch(() => {
        if (!signal.aborted) fail(true)
      })
    return () => controller.abort()
  }, [attempt])
  useEffect(() => {
    if (!profile || editing) return
    let disposed = false
    const checkDate = () => {
      if (new Intl.DateTimeFormat('sv-SE').format(new Date()) !== profile.today) {
        request<Profile>('/profile')
          .then((current) => {
            if (!disposed && current) setProfile(current)
          })
          .catch(() => {
            if (!disposed) fail(true)
          })
      }
    }
    const timer = setInterval(checkDate, 60000)
    window.addEventListener('focus', checkDate)
    return () => {
      disposed = true
      clearInterval(timer)
      window.removeEventListener('focus', checkDate)
    }
  }, [editing, profile])
  return (
    <main className="stack">
      <header>
        <h1>
          <CalendarDays aria-hidden="true" />
          День
        </h1>
        {profile && !editing && (
          <nav className="actions">
            <a href="#activities">Развлечения</a>
            <a href="#feed">Новости</a>
            <span className="topics">
              {catalog
                ?.filter((item) => profile.interest_ids.includes(item.id))
                .map((item) => item.label)
                .join(' · ')}
            </span>
            <button className="account" aria-label="Профиль" onClick={() => edit(true)}>
              <UserRound aria-hidden="true" />
              <span>
                Профиль
                <small>
                  {ageLabel(profile.age)} · {profile.zodiac}
                </small>
              </span>
            </button>
          </nav>
        )}
      </header>
      {failed ? (
        <div role="alert">
          Не удалось загрузить профиль.{' '}
          <button
            onClick={() => {
              fail(false)
              reload(attempt + 1)
            }}
          >
            Повторить
          </button>
        </div>
      ) : !catalog ? (
        <p role="status">Загружаем профиль…</p>
      ) : (editing || !profile) && (
        <ProfileForm
          initial={profile}
          interests={catalog}
          cancel={() => edit(false)}
          saved={(next) => {
            setProfile(next)
            edit(false)
          }}
        />
      )}
      {/* Сохраняем очереди записей дат и реакций при переходе в редактор. */}
      {profile && (
        <div className="grid" hidden={editing}>
          <Calendar
            zodiac={profile.zodiac}
            selected={profile.selected_date}
            today={profile.today}
            onSelect={(selected_date) => setProfile((old) => old && { ...old, selected_date })}
          />
          <div className="stack cabinet">
            <Feed interests={profile.interest_ids.join(',')} />
          </div>
        </div>
      )}
    </main>
  )
}
