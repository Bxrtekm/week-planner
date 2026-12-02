import { Card } from '../ui.jsx'
import { WEEK_TILE_CLASSES, WEEK_TILE_LABELS } from '../../lib/labels.js'
import { formatDate, nextWeekLabel } from '../../lib/timetable.js'

// `pending`: trwa zapis poprzedniej zmiany; kafelki są wtedy nieaktywne, żeby szybkie
// klikanie nie wysyłało kilku zmian naraz.
export default function WeeksSection({ weeks, disabled, pending, onChange, error }) {
  return (
    <Card className={disabled ? 'opacity-50' : ''}>
      <h2 className="mb-1 text-lg font-semibold">2. Tygodnie A/B</h2>
      <p className="mb-3 text-sm text-muted">
        Kliknij kafelek, aby przełączyć tydzień: A, B, wolny.
      </p>
      {disabled ? (
        <p className="text-sm text-muted">Najpierw zapisz semestr.</p>
      ) : (
        <div className="grid grid-cols-3 gap-2 sm:grid-cols-6 lg:grid-cols-8">
          {weeks.map((week) => (
            <button
              key={week.week_start}
              type="button"
              disabled={pending}
              onClick={() => onChange(week.week_start, nextWeekLabel(week.label))}
              className={`rounded-lg border px-2 py-2 text-center text-sm transition hover:opacity-80 disabled:cursor-wait disabled:opacity-60 ${WEEK_TILE_CLASSES[week.label]}`}
            >
              <span className="block text-base font-semibold">{WEEK_TILE_LABELS[week.label]}</span>
              <span className="block text-xs">{formatDate(week.week_start).slice(0, 5)}</span>
            </button>
          ))}
        </div>
      )}
      {error && (
        <p role="alert" className="mt-3 text-sm text-red-600">
          {error}
        </p>
      )}
    </Card>
  )
}
