import { useState } from 'react'
import { Button, Card, ConfirmDialog } from '../ui.jsx'
import { describeException, formatDate } from '../../lib/timetable.js'
import ExceptionFormModal from './ExceptionFormModal.jsx'

export default function ExceptionsSection({
  semester,
  exceptions,
  disabled,
  pending,
  onCreate,
  onDelete,
  error,
}) {
  const [adding, setAdding] = useState(false)
  const [toDelete, setToDelete] = useState(null)

  return (
    <Card className={disabled ? 'opacity-50' : ''}>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-lg font-semibold">3. Wyjątki z kalendarza akademickiego</h2>
        <Button variant="outline" disabled={disabled} onClick={() => setAdding(true)}>
          + Dodaj wyjątek
        </Button>
      </div>
      {disabled ? (
        <p className="text-sm text-muted">Najpierw zapisz semestr.</p>
      ) : exceptions.length === 0 ? (
        <p className="text-sm text-muted">Brak wyjątków.</p>
      ) : (
        <ul className="divide-y divide-border">
          {exceptions.map((exc) => (
            <li key={exc.id} className="flex items-center justify-between gap-3 py-2 text-sm">
              <span>
                <span className="font-medium">{formatDate(exc.date)}</span>
                {' – '}
                {describeException(exc)}
                {exc.note && <span className="text-muted">{` (${exc.note})`}</span>}
              </span>
              <Button variant="ghost" disabled={pending} onClick={() => setToDelete(exc)}>
                Usuń
              </Button>
            </li>
          ))}
        </ul>
      )}
      {error && (
        <p role="alert" className="mt-3 text-sm text-red-600">
          {error}
        </p>
      )}
      {adding && (
        <ExceptionFormModal
          semester={semester}
          onClose={() => setAdding(false)}
          onSubmit={onCreate}
        />
      )}
      <ConfirmDialog
        open={toDelete !== null}
        title="Usunąć wyjątek?"
        description={toDelete ? formatDate(toDelete.date) : null}
        confirmLabel="Usuń"
        onCancel={() => setToDelete(null)}
        onConfirm={async () => {
          const target = toDelete
          setToDelete(null)
          await onDelete(target)
        }}
      />
    </Card>
  )
}
