import { Card } from './ui.jsx'
import { formatDayTitle } from '../lib/dates.js'

export default function StatTiles({ stats }) {
  const next = stats.nextDeadline
  const tiles = [
    { label: 'Zajęcia w tym tygodniu', value: String(stats.classesThisWeek) },
    { label: 'Zadania do zrobienia', value: String(stats.todoCount) },
    {
      label: 'Najbliższy termin',
      value: next ? next.title : '—',
      hint: next ? formatDayTitle(next.deadline) : null,
    },
  ]
  return (
    <div className="grid gap-4 sm:grid-cols-3">
      {tiles.map((tile) => (
        <Card key={tile.label}>
          <p className="text-sm text-muted">{tile.label}</p>
          <p className="mt-1 truncate text-2xl font-semibold" title={tile.value}>
            {tile.value}
          </p>
          {tile.hint && <p className="text-xs text-muted">{tile.hint}</p>}
        </Card>
      ))}
    </div>
  )
}
