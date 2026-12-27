import { useEffect, useState } from 'react'
import { components } from '../api/types'
import { request } from '../api/client'
import { Dialog } from '../ui/Dialog'
import { signals } from './Explanation'
import { ArticleActions, ArticleData, Change } from './ArticleActions'

type Summary = components['schemas']['Adaptation']
type List = 'favorites' | 'hidden' | 'active'
export function Curation({
  version,
  mode,
  allHidden,
  busy,
  reset,
  change,
}: {
  version: number
  mode?: Summary['mode']
  allHidden: boolean
  busy: boolean
  reset: () => void
  change: Change
}) {
  const [dialog, open] = useState(false)
  const [confirm, ask] = useState(false)
  const [tab, choose] = useState<List>('active')
  const [summary, setSummary] = useState<Summary>()
  const [rows, show] = useState<ArticleData[]>()
  const [failure, fail] = useState(false)
  const [attempt, retry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    fail(false)
    Promise.all([
      request<Summary>('/adaptation', 'GET', undefined, signal),
      dialog && tab !== 'active'
        ? request<ArticleData[]>('/articles?list=' + tab, 'GET', undefined, signal)
        : undefined,
    ])
      .then(([next, items]) => {
        if (!signal.aborted) {
          setSummary(next)
          show(items)
        }
      })
      .catch(() => {
        if (!signal.aborted) fail(true)
      })
    return () => controller.abort()
  }, [dialog, version, tab, attempt, busy])
  return (
    <div className="actions">
      <p>{mode === 'semantic' ? 'По смыслу' : 'По словам'}</p>
      <button onClick={() => open(true)}>Настроить</button>
      {allHidden && (
        <button onClick={() => {choose('hidden'); show(undefined); open(true)}}>
          Открыть скрытые
        </button>
      )}
      {dialog && (
        <Dialog title="Настройки подборки" close={() => open(false)}>
          <div className="stack">
            <p>{mode === 'semantic' ? 'Смысловое сходство' : 'Сопоставление по словам'}</p>
            <div className="reactions">
              {(['active', 'favorites', 'hidden'] as const).map((value, index) => (
                <button
                  key={value}
                  aria-pressed={tab === value}
                  onClick={() => {
                    choose(value)
                    show(undefined)
                  }}
                >
                  {['История', 'Избранное', 'Скрытые'][index]}
                </button>
              ))}
            </div>
            {failure ? (
              <p role="alert">
                Не удалось загрузить список{' '}
                <button onClick={() => retry((n) => n + 1)}>Повторить</button>
              </p>
            ) : tab === 'active' ? (
              summary?.active.length ? (
                summary.active.map((item) => (
                  <p key={item.article_id}>
                    {signals[item.signal]} · {item.title}
                  </p>
                ))
              ) : (
                <p>Пока нет действий</p>
              )
            ) : !rows ? (
              <p role="status">Загружаем…</p>
            ) : !rows.length ? (
              <p>Список пуст</p>
            ) : (
              rows.map((item) => (
                <article key={item.id}>
                  <h3>{item.title}</h3>
                  <ArticleActions article={item} change={change} busy={busy} />
                </article>
              ))
            )}
            <button disabled={busy} onClick={() => ask(true)}>
              Сбросить подборку
            </button>
          </div>
          {confirm && (
            <Dialog title="Сбросить подборку?" close={() => ask(false)}>
              <p>
                Оценки и история открытий удалятся. Скрытые статьи вернутся в ленту. Закладки
                сохранятся и перестанут влиять на подборку. Интересы и привычки останутся.
              </p>
              <div className="actions">
                <button autoFocus disabled={busy} onClick={() => ask(false)}>
                  Отмена
                </button>
                <button
                  disabled={busy}
                  onClick={() => {
                    ask(false)
                    open(false)
                    reset()
                  }}
                >
                  Сбросить
                </button>
              </div>
            </Dialog>
          )}
        </Dialog>
      )}
    </div>
  )
}
