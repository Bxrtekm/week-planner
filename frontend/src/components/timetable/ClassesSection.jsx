import { useState } from 'react'
import { Button, Card, ConfirmDialog } from '../ui.jsx'
import { WEEKDAY_NAMES } from '../../lib/dates.js'
import { CLASS_FORMS, CLASS_WEEKS } from '../../lib/labels.js'
import { shortTime } from '../../lib/timetable.js'
import ClassFormModal from './ClassFormModal.jsx'

export default function ClassesSection({
  classes,
  disabled,
  pending,
  onCreate,
  onUpdate,
  onDelete,
  error,
}) {
  // `null` = zamknięte, `{}` = nowe zajęcia, obiekt z `id` = edycja
  const [editing, setEditing] = useState(null)
  const [toDelete, setToDelete] = useState(null)

  return (
    <Card className={disabled ? 'opacity-50' : ''}>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-lg font-semibold">4. Zajęcia cykliczne</h2>
        <Button variant="outline" disabled={disabled} onClick={() => setEditing({})}>
          + Dodaj zajęcia
        </Button>
      </div>
      {disabled ? (
        <p className="text-sm text-muted">Najpierw zapisz semestr.</p>
      ) : classes.length === 0 ? (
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
              {classes.map((item) => (
                <tr key={item.id}>
                  <td className="py-2 pr-3 font-medium">{item.subject}</td>
                  <td className="py-2 pr-3">{CLASS_FORMS[item.form]}</td>
                  <td className="py-2 pr-3">{WEEKDAY_NAMES[item.weekday].full}</td>
                  <td className="py-2 pr-3">
                    {shortTime(item.start_time)}–{shortTime(item.end_time)}
                  </td>
                  <td className="py-2 pr-3">{CLASS_WEEKS[item.weeks]}</td>
                  <td className="py-2 pr-3">{item.room ?? ''}</td>
                  <td className="py-2 pr-3">{item.lecturer ?? ''}</td>
                  <td className="whitespace-nowrap py-2 text-right">
                    <Button variant="ghost" onClick={() => setEditing(item)}>
                      Edytuj
                    </Button>
                    <Button variant="ghost" disabled={pending} onClick={() => setToDelete(item)}>
                      Usuń
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {error && (
        <p role="alert" className="mt-3 text-sm text-red-600">
          {error}
        </p>
      )}
      {editing && (
        <ClassFormModal
          item={editing.id ? editing : null}
          onClose={() => setEditing(null)}
          onSubmit={(payload) =>
            editing.id ? onUpdate(editing.id, payload) : onCreate(payload)
          }
        />
      )}
      <ConfirmDialog
        open={toDelete !== null}
        title="Usunąć zajęcia?"
        description={
          toDelete
            ? `${toDelete.subject}: usunięte zostaną wszystkie terminy tych zajęć.`
            : null
        }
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
