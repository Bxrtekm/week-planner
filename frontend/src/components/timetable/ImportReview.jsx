import { useState } from 'react'
import { Button, Card, Field, INPUT_CLASS } from '../ui.jsx'
import { apiPost } from '../../lib/api.js'
import { WEEKDAY_NAMES } from '../../lib/dates.js'
import {
  classToForm,
  draftToForm,
  draftToPayload,
  draftWarnings,
  exceptionToForm,
  isIsoDate,
  semesterIncomplete,
  weekWarnings,
} from '../../lib/importDraft.js'
import {
  CLASS_FORMS,
  CLASS_WEEKS,
  WEEK_TILE_CLASSES,
  WEEK_TILE_LABELS,
} from '../../lib/labels.js'
import { describeException, formatDate, nextWeekLabel } from '../../lib/timetable.js'
import ClassFormModal from './ClassFormModal.jsx'
import ExceptionFormModal from './ExceptionFormModal.jsx'

const WARNING_ROW = 'bg-amber-50 dark:bg-amber-950/40'
const WARNING_MARK = (
  <span className="mr-1 text-amber-700 dark:text-amber-300" title="Do sprawdzenia">
    ⚠
  </span>
)

const dateLabel = (value) => (isIsoDate(value) ? formatDate(value) : '—')

function exceptionLabel(exc) {
  if (exc.kind === 'day_off') return describeException(exc)
  if (exc.kind === 'swap' && exc.swap_weekday !== null && exc.swap_week_label) {
    return describeException(exc)
  }
  return exc.kind === 'swap' ? 'zamiana (uzupełnij dzień i tydzień)' : 'rodzaj do uzupełnienia'
}

const requestErrorMessage = (error) =>
  error instanceof TypeError ? 'Brak połączenia z aplikacją' : error.message

// Ekran zatwierdzania szkicu planu ze zdjęć. Wszystkie zmiany są lokalne; plan
// zmienia się dopiero po „Zatwierdź plan” (`POST /api/proposals/{id}/apply`).
// `onApplied(occurrences)` po zatwierdzeniu, `onCancel()` po odrzuceniu szkicu.
export default function ImportReview({ proposalId, draft: initialDraft, onCancel, onApplied }) {
  const [draft, setDraft] = useState(() => draftToForm(initialDraft))
  const [error, setError] = useState(null)
  const [pending, setPending] = useState(false)
  // `null` = zamknięte, `{ index: null }` = nowa pozycja, `{ index }` = edycja
  const [editingClass, setEditingClass] = useState(null)
  const [editingException, setEditingException] = useState(null)

  const update = (key, change) => setDraft((prev) => ({ ...prev, [key]: change(prev[key]) }))
  const replaceAt = (index, value) => (items) =>
    index === null ? [...items, value] : items.map((item, i) => (i === index ? value : item))
  const removeAt = (index) => (items) => items.filter((_, i) => i !== index)
  const setSemester = (name) => (e) =>
    update('semester', (semester) => ({ ...semester, [name]: e.target.value }))

  const cycleWeek = (index) =>
    update('week_labels', (weeks) =>
      weeks.map((week, i) =>
        i === index ? { ...week, label: week.label ? nextWeekLabel(week.label) : 'A' } : week,
      ),
    )

  const submit = async () => {
    setPending(true)
    setError(null)
    let result
    try {
      result = await apiPost(`/proposals/${proposalId}/apply`, {
        payload: draftToPayload(draft),
      })
    } catch (err) {
      setError(`Nie udało się zatwierdzić planu: ${requestErrorMessage(err)}`)
      setPending(false)
      return
    }
    if (result?.status !== 'applied') {
      // Szkic zostaje na ekranie, żeby można go było poprawić albo wysłać ponownie.
      setError(`Nie udało się zatwierdzić planu: ${result?.error ?? 'nieznany błąd'}`)
      setPending(false)
      return
    }
    onApplied(result.occurrences)
  }

  const cancel = async () => {
    setPending(true)
    try {
      await apiPost(`/proposals/${proposalId}/reject`)
    } catch {
      // Nieodrzucony szkic importu nigdzie się nie wyświetla; plan zostaje bez zmian.
    }
    onCancel()
  }

  const warnings = draftWarnings(draft)
  const semesterWarning = semesterIncomplete(draft.semester)
  const weekFlags = weekWarnings(draft.week_labels, draft.semester)

  return (
    <div className="space-y-4">
      <div
        role="status"
        className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-100"
      >
        <p className="font-medium">Obecny plan zajęć zostanie zastąpiony.</p>
        <p>
          Sprawdź odczytany plan i popraw go przed zatwierdzeniem. Wydarzenia i zadania
          dodane ręcznie zostaną.
        </p>
        {warnings > 0 && <p className="mt-1">⚠ Pozycje do sprawdzenia: {warnings}</p>}
        {draft.warnings.length > 0 && (
          <details className="mt-1">
            <summary className="cursor-pointer">Uwagi z odczytu zdjęć</summary>
            <ul className="mt-1 list-disc pl-5">
              {draft.warnings.map((text, index) => (
                <li key={index}>{text}</li>
              ))}
            </ul>
          </details>
        )}
      </div>

      <Card className={semesterWarning ? 'border-amber-400 dark:border-amber-600' : ''}>
        <h2 className="mb-3 text-lg font-semibold">
          {semesterWarning && WARNING_MARK}1. Semestr
        </h2>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="Nazwa">
            <input
              className={INPUT_CLASS}
              value={draft.semester.name}
              onChange={setSemester('name')}
            />
          </Field>
          <Field label="Pierwszy dzień zajęć">
            <input
              type="date"
              className={INPUT_CLASS}
              value={draft.semester.start_date}
              onChange={setSemester('start_date')}
            />
          </Field>
          <Field label="Ostatni dzień zajęć">
            <input
              type="date"
              className={INPUT_CLASS}
              value={draft.semester.end_date}
              onChange={setSemester('end_date')}
            />
          </Field>
        </div>
        {semesterWarning && (
          <p className="mt-3 text-sm text-amber-800 dark:text-amber-300">
            Podaj nazwę oraz pierwszy i ostatni dzień zajęć — bez nich planu nie da się
            zapisać.
          </p>
        )}
      </Card>

      <Card>
        <h2 className="mb-1 text-lg font-semibold">2. Tygodnie A/B</h2>
        <p className="mb-3 text-sm text-muted">
          Kliknij kafelek, aby przełączyć tydzień: A, B, wolny. Tygodnie, których tu nie
          ma, zostaną ustawione na przemian A i B. ⚠ oznacza tydzień, który nie zaczyna
          się w poniedziałek, jest poza semestrem albo się powtarza — popraw semestr albo
          usuń tydzień.
        </p>
        {draft.week_labels.length === 0 ? (
          <p className="text-sm text-muted">Brak tygodni w odczytanym planie.</p>
        ) : (
          <div className="grid grid-cols-3 gap-2 sm:grid-cols-6 lg:grid-cols-8">
            {draft.week_labels.map((week, index) => (
              <div key={index} className="space-y-1">
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => cycleWeek(index)}
                  className={`w-full rounded-lg border px-2 py-2 text-center text-sm transition hover:opacity-80 disabled:cursor-wait disabled:opacity-60 ${
                    WEEK_TILE_CLASSES[week.label] ?? 'border-border bg-surface text-foreground'
                  } ${weekFlags[index] ? 'ring-2 ring-amber-400 dark:ring-amber-500' : ''}`}
                >
                  <span className="block text-base font-semibold">
                    {weekFlags[index] && '⚠ '}
                    {WEEK_TILE_LABELS[week.label] ?? '?'}
                  </span>
                  <span className="block text-xs">
                    {isIsoDate(week.week_start)
                      ? formatDate(week.week_start).slice(0, 5)
                      : String(week.week_start ?? '—')}
                  </span>
                </button>
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => update('week_labels', removeAt(index))}
                  className="w-full text-xs text-muted hover:text-foreground"
                >
                  Usuń
                </button>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">3. Wyjątki z kalendarza akademickiego</h2>
          <Button
            variant="outline"
            disabled={pending}
            onClick={() => setEditingException({ index: null })}
          >
            + Dodaj wyjątek
          </Button>
        </div>
        {draft.exceptions.length === 0 ? (
          <p className="text-sm text-muted">Brak wyjątków.</p>
        ) : (
          <ul className="divide-y divide-border">
            {draft.exceptions.map((exc, index) => (
              <li
                key={index}
                className={`flex items-center justify-between gap-3 px-1 py-2 text-sm ${
                  exc.uncertain ? WARNING_ROW : ''
                }`}
              >
                <span>
                  {exc.uncertain && WARNING_MARK}
                  <span className="font-medium">{dateLabel(exc.date)}</span>
                  {' – '}
                  {exceptionLabel(exc)}
                  {exc.note && <span className="text-muted">{` (${exc.note})`}</span>}
                </span>
                <span className="whitespace-nowrap">
                  <Button
                    variant="ghost"
                    disabled={pending}
                    onClick={() => setEditingException({ index })}
                  >
                    Edytuj
                  </Button>
                  <Button
                    variant="ghost"
                    disabled={pending}
                    onClick={() => update('exceptions', removeAt(index))}
                  >
                    Usuń
                  </Button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">4. Zajęcia cykliczne</h2>
          <Button
            variant="outline"
            disabled={pending}
            onClick={() => setEditingClass({ index: null })}
          >
            + Dodaj zajęcia
          </Button>
        </div>
        {draft.classes.length === 0 ? (
          <p className="text-sm text-muted">Brak zajęć.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-muted">
                <tr>
                  <th className="py-1 pr-3 font-medium">Przedmiot</th>
                  <th className="py-1 pr-3 font-medium">Forma</th>
                  <th className="py-1 pr-3 font-medium">Dzień</th>
                  <th className="py-1 pr-3 font-medium">Godziny</th>
                  <th className="py-1 pr-3 font-medium">Tydzień</th>
                  <th className="py-1 pr-3 font-medium">Sala</th>
                  <th className="py-1 pr-3 font-medium">Prowadzący</th>
                  <th className="py-1" />
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {draft.classes.map((item, index) => (
                  <tr key={index} className={item.uncertain ? WARNING_ROW : ''}>
                    <td className="py-2 pr-3 font-medium">
                      {item.uncertain && WARNING_MARK}
                      {item.subject || '—'}
                    </td>
                    <td className="py-2 pr-3">{CLASS_FORMS[item.form] ?? '—'}</td>
                    <td className="py-2 pr-3">{WEEKDAY_NAMES[item.weekday]?.full ?? '—'}</td>
                    <td className="py-2 pr-3">
                      {item.start_time || '?'}–{item.end_time || '?'}
                    </td>
                    <td className="py-2 pr-3">{CLASS_WEEKS[item.weeks]}</td>
                    <td className="py-2 pr-3">{item.room}</td>
                    <td className="py-2 pr-3">{item.lecturer}</td>
                    <td className="whitespace-nowrap py-2 text-right">
                      <Button
                        variant="ghost"
                        disabled={pending}
                        onClick={() => setEditingClass({ index })}
                      >
                        Edytuj
                      </Button>
                      <Button
                        variant="ghost"
                        disabled={pending}
                        onClick={() => update('classes', removeAt(index))}
                      >
                        Usuń
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button variant="outline" onClick={cancel} disabled={pending}>
          Anuluj
        </Button>
        <Button onClick={submit} disabled={pending}>
          Zatwierdź plan
        </Button>
      </div>

      {editingClass && (
        <ClassFormModal
          draft
          item={editingClass.index === null ? null : draft.classes[editingClass.index]}
          onClose={() => setEditingClass(null)}
          onSubmit={(payload) =>
            update('classes', replaceAt(editingClass.index, classToForm(payload)))
          }
        />
      )}
      {editingException && (
        <ExceptionFormModal
          semester={draft.semester}
          item={editingException.index === null ? null : draft.exceptions[editingException.index]}
          onClose={() => setEditingException(null)}
          onSubmit={(payload) =>
            update('exceptions', replaceAt(editingException.index, exceptionToForm(payload)))
          }
        />
      )}
    </div>
  )
}
