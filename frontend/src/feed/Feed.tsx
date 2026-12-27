import { useEffect, useState, useRef, useLayoutEffect } from 'react'
import { request } from '../api/client'
import { components } from '../api/types'
import { Curation } from './Curation'
import { Change } from './ArticleActions'
import { Article } from './Article'

type FeedData = components['schemas']['Feed']
const messages = {
  loading: 'Загружаем новости…',
  no_items: 'Пока нет публикаций',
  all_hidden: 'Все новости скрыты',
  unavailable: 'Не удалось загрузить новости',
}

export function Feed({ interests }: { interests: string }) {
  const [data, setData] = useState<FeedData>()
  const [error, setError] = useState('')
  const [attempt, reload] = useState(0)
  const [posting, post] = useState(false)
  const [writing, write] = useState(false)
  const [notice, announce] = useState('')
  const [again, retry] = useState<(() => void) | null>(null)
  const position = useRef<{ node: HTMLElement; top: number } | undefined>(undefined)
  const serial = useRef(Promise.resolve())
  const pending = useRef(0)
  useLayoutEffect(() => {
    const before = position.current
    if (!before) return
    if (before.node.isConnected) {
      before.node.focus({ preventScroll: true })
      window.scrollBy(0, before.node.getBoundingClientRect().top - before.top)
    } else {
      document.querySelector<HTMLElement>('#feed h2')?.focus({ preventScroll: true })
    }
    position.current = undefined
  }, [data])
  function mutate(path: string, method: string, body: unknown, message: string, id?: number) {
    pending.current++
    write(true)
    retry(null)
    announce('Сохраняем…')
    serial.current = serial.current.then(async () => {
      try {
        await request(path, method, body)
        const node = document.activeElement
        if (node instanceof HTMLElement && node.closest('article')) {
          position.current = { node, top: node.getBoundingClientRect().top }
        }
        announce(message)
        if (id && message === 'Статья скрыта') retry(() => () => change(id, { hidden: false }))
      } catch {
        announce('Не удалось сохранить действие')
        retry(() => () => mutate(path, method, body, message, id))
      } finally {
        if (--pending.current === 0) {
          write(false)
          reload((n) => n + 1)
        }
      }
    })
  }
  const change: Change = (id, patch) => {
    if (writing && !patch.opened) return
    mutate(
      '/articles/' + id + '/state',
      'PATCH',
      patch,
      patch.hidden ? 'Статья скрыта' : 'Действие сохранено',
      id,
    )
  }
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    let timer: number
    async function read() {
      try {
        const result = await request<FeedData>('/feed', 'GET', undefined, signal)
        if (signal.aborted || pending.current) return
        setData(result)
        setError('')
        timer = window.setTimeout(
          read,
          result.refreshing ? 800 : result.mode === 'lexical' ? 8000 : 60000,
        )
      } catch {
        if (!signal.aborted) setError('Не удалось загрузить новости')
      }
    }
    read()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [attempt, interests])
  async function refresh() {
    post(true)
    try {
      await request('/feed/refresh', 'POST')
      reload((n) => n + 1)
    } catch {
      setError('Не удалось обновить новости')
    } finally {
      post(false)
    }
  }
  const busy = posting || data?.refreshing
  const partial = data?.sources.some((source) => source.status === 'error')
  return (
    <section className="stack feed" id="feed">
      <div className="actions">
        <h2 tabIndex={-1}>Новости</h2>
        <button disabled={busy} onClick={refresh}>
          {busy ? 'Обновляем…' : partial || error ? 'Повторить' : 'Обновить'}
        </button>
      </div>
      <Curation
        busy={writing}
        change={change}
        version={attempt}
        mode={data?.mode}
        allHidden={data?.empty_reason === 'all_hidden'}
        reset={() => mutate('/adaptation/reset', 'POST', undefined, 'Подборка сброшена')}
      />
      <div role="status">
        {notice}
        {again && (
          <button onClick={again}>{notice === 'Статья скрыта' ? 'Отменить' : 'Повторить'}</button>
        )}
      </div>
      {data?.demo && <strong className="demo">Демонстрационные данные</strong>}
      {!data && !error && (
        <div role="status">
          Загружаем новости…
          <div className="skeleton" />
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      {data && (
        <>
          <div role="status">
            {data.sources.map((source) => (
              <p key={source.id}>
                {source.name} ·{' '}
                {source.status === 'error'
                  ? source.last_success_at
                    ? 'Сохранённая копия'
                    : 'Источник недоступен'
                  : source.status === 'pending'
                    ? 'Загрузка…'
                    : source.status === 'empty'
                      ? 'Нет публикаций'
                      : 'Обновлено'}
                {source.last_success_at && (
                  <time dateTime={source.last_success_at}>
                    {' · ' +
                      new Date(source.last_success_at).toLocaleString('ru-RU', {
                        dateStyle: 'medium',
                        timeStyle: 'short',
                      })}
                  </time>
                )}
              </p>
            ))}
            {data.empty_reason && <p>{messages[data.empty_reason]}</p>}
          </div>
          {data.items.map((item) => (
            <Article change={change} busy={writing} item={item} key={item.article.id} />
          ))}
        </>
      )}
    </section>
  )
}
