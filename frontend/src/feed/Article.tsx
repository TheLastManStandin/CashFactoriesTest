import { ArticleActions, Change } from './ArticleActions'
import { Explanation } from './Explanation'
import { components } from '../api/types'

export type Entry = components['schemas']['Recommendation']

export function Article({ item, change, busy }: { item: Entry; change: Change; busy: boolean }) {
  const { article, explanation } = item
  const published = article.published_at
  return (
    <article id={'article-' + article.id} className="stack">
      <p>
        {article.source_name} ·{' '}
        {published ? (
          <time dateTime={published}>
            {new Date(published).toLocaleString('ru-RU', {
              dateStyle: 'medium',
              timeStyle: 'short',
            })}
          </time>
        ) : (
          'Время публикации неизвестно'
        )}
      </p>
      <h3>
        <a
          href={article.url}
          onClick={() => change(article.id, { opened: true })}
          target="_blank"
          rel="noopener noreferrer"
        >
          {article.title}
        </a>
      </h3>
      <p>{explanation.reason}</p>
      <Explanation value={explanation} />
      <ArticleActions article={article} change={change} busy={busy} />
    </article>
  )
}
