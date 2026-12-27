import { components } from '../api/types'

export type ArticleData = components['schemas']['Article']
export type Change = (id: number, patch: components['schemas']['StatePatch']) => void

export function ArticleActions({
  article,
  change,
  busy,
}: {
  article: ArticleData
  change: Change
  busy: boolean
}) {
  const { id, state } = article
  return (
    <div className="reactions" role="group" aria-label={'Действия · ' + article.title}>
      {([1, -1] as const).map((value) => (
        <button
          key={value}
          aria-pressed={state.rating === value}
          aria-disabled={busy}
          onClick={() => change(id, { rating: state.rating === value ? 0 : value })}
        >
          {value === 1 ? 'Интересно' : 'Не интересно'}
        </button>
      ))}
      <button
        aria-pressed={state.favorite}
        aria-disabled={busy}
        onClick={() => change(id, { favorite: !state.favorite })}
      >
        {state.favorite ? 'В избранном' : 'В избранное'}
      </button>
      <button aria-disabled={busy} onClick={() => change(id, { hidden: !state.hidden })}>
        {state.hidden ? 'Вернуть' : 'Скрыть'}
      </button>
      {state.favorite && !state.favorite_active && <p>Не влияет на подборку</p>}
    </div>
  )
}
