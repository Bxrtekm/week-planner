import { useState } from 'react'
import { Button, ConfirmDialog, Field, INPUT_CLASS, Modal } from './ui.jsx'
import { apiDelete, apiPatch, apiPost } from '../lib/api.js'
import {
  emptyTaskForm,
  saveErrorMessage,
  taskFormToPayload,
  taskToForm,
  validateTaskForm,
} from '../lib/forms.js'
import { PRIORITIES } from '../lib/labels.js'

// `task` (obiekt z API) = edycja; bez niego tworzenie nowego zadania.
export default function TaskFormModal({ task, onClose, onSaved }) {
  const isEdit = task != null
  const [form, setForm] = useState(() => (isEdit ? taskToForm(task) : emptyTaskForm()))
  const [errors, setErrors] = useState([])
  const [pending, setPending] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [deleteError, setDeleteError] = useState(null)

  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    const problems = validateTaskForm(form)
    setErrors(problems)
    if (problems.length > 0) return
    setPending(true)
    try {
      const payload = taskFormToPayload(form)
      if (isEdit) await apiPatch(`/tasks/${task.id}`, payload)
      else await apiPost('/tasks', payload)
    } catch (error) {
      setErrors([saveErrorMessage(error)])
      setPending(false)
      return
    }
    await onSaved()
    onClose()
  }

  const remove = async () => {
    setPending(true)
    try {
      await apiDelete(`/tasks/${task.id}`)
    } catch (error) {
      setDeleteError(saveErrorMessage(error))
      setPending(false)
      return
    }
    await onSaved()
    onClose()
  }

  return (
    <>
      <Modal
        open={!confirmOpen}
        title={isEdit ? 'Edytuj zadanie' : 'Nowe zadanie'}
        onClose={onClose}
      >
        <form className="space-y-3" onSubmit={submit} noValidate>
          <Field label="Tytuł">
            <input className={INPUT_CLASS} value={form.title} onChange={set('title')} autoFocus />
          </Field>
          <Field label="Opis">
            <textarea
              rows={3}
              className={INPUT_CLASS}
              value={form.description}
              onChange={set('description')}
            />
          </Field>
          <Field label="Termin">
            <input
              type="datetime-local"
              className={INPUT_CLASS}
              value={form.deadline}
              onChange={set('deadline')}
            />
          </Field>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Priorytet">
              <select className={INPUT_CLASS} value={form.priority} onChange={set('priority')}>
                {Object.entries(PRIORITIES).map(([value, { label }]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Szacowany czas (min)">
              <input
                type="number"
                min="1"
                className={INPUT_CLASS}
                value={form.estimated_minutes}
                onChange={set('estimated_minutes')}
              />
            </Field>
            <Field label="Status">
              <select className={INPUT_CLASS} value={form.status} onChange={set('status')}>
                <option value="todo">do zrobienia</option>
                <option value="done">zrobione</option>
              </select>
            </Field>
          </div>
          <fieldset className="space-y-2 rounded-lg border border-border p-3">
            <legend className="px-1 text-sm font-medium">Zaplanuj na</legend>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Początek">
                <input
                  type="datetime-local"
                  className={INPUT_CLASS}
                  value={form.scheduled_start}
                  onChange={set('scheduled_start')}
                />
              </Field>
              <Field label="Koniec">
                <input
                  type="datetime-local"
                  className={INPUT_CLASS}
                  value={form.scheduled_end}
                  onChange={set('scheduled_end')}
                />
              </Field>
            </div>
            <p className="text-xs text-muted">
              Pusty koniec = początek + szacowany czas. Puste pola = bez zaplanowania.
            </p>
          </fieldset>
          {errors.length > 0 && (
            <ul role="alert" className="space-y-1 text-sm text-red-600">
              {errors.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          )}
          <div className="flex items-center justify-between gap-2 pt-2">
            <div>
              {isEdit && (
                <Button variant="danger" disabled={pending} onClick={() => setConfirmOpen(true)}>
                  Usuń
                </Button>
              )}
            </div>
            <div className="flex gap-2">
              <Button variant="outline" onClick={onClose} disabled={pending}>
                Anuluj
              </Button>
              <Button type="submit" disabled={pending}>
                Zapisz
              </Button>
            </div>
          </div>
        </form>
      </Modal>
      <ConfirmDialog
        open={confirmOpen}
        title="Usunąć zadanie?"
        description="Tej operacji nie można cofnąć."
        confirmLabel="Usuń"
        onConfirm={remove}
        onCancel={() => {
          setConfirmOpen(false)
          setDeleteError(null)
        }}
        pending={pending}
        error={deleteError}
      />
    </>
  )
}
