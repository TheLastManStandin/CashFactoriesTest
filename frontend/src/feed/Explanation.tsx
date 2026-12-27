import { Entry } from './Article'

const points = new Intl.NumberFormat('ru-RU', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  signDisplay: 'exceptZero',
})
export const signals = {
  like: 'Интересно',
  dislike: 'Не интересно',
  hidden: 'Скрытие',
  favorite: 'Закладка',
  opened: 'Открытие',
}

export function Explanation({ value }: { value: Entry['explanation'] }) {
  return (
    <details>
      <summary>Почему эта новость?</summary>
      <p>
        {value.interest?.label ?? 'Нет совпадения с интересами'} ·{' '}
        {points.format(value.interest_points)}
      </p>
      <p>Свежесть · {points.format(value.freshness_points)}</p>
      {[value.positive, value.negative].map((effect, index) => (
        <p key={index}>
          {effect
            ? signals[effect.signal] + ' · ' + effect.title + ' · ' + points.format(effect.points)
            : (index ? 'Отрицательный' : 'Положительный') + ' вклад · 0,00'}
        </p>
      ))}
      <strong>
        Итого ·{' '}
        {value.score.toLocaleString('ru-RU', {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        })}
      </strong>
    </details>
  )
}
