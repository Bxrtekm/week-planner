import { useState } from 'react'
import { Button, ConfirmDialog, Field, INPUT_CLASS, Modal } from './ui.jsx'
import { apiDelete, apiPatch, apiPost } from '../lib/api.js'
import {
  emptyEventForm,
  eventFormToPayload,
  eventToForm,
  saveErrorMessage,
  validateEventForm,
} from '../lib/forms.js'
import { EVENT_KINDS } from '../lib/labels.js'

// `event` (obiekt z API) = edycja; bez niego tworzenie nowego wydarzenia.
export default function EventFormModal({ event, defaultDate, onClose, onSaved }) {
  const isEdit = event != null
  const isSeries = isEdit && event.series_id != null
  const [form, setForm] = useState(() =>
    isEdit ? eventToForm(event) : emptyEventForm(defaultDate),
  )
  const [errors, setErrors] = useState([])
  const [pending, setPending] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [deleteError, setDeleteError] = useState(null)

  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    const problems = validateEventForm(form)
    setErrors(problems)
    if (problems.length > 0) return
    setPending(true)
    try {
      const payload = eventFormToPayload(form)
      if (isEdit) await apiPatch(`/events/${event.id}`, payload)
      else await apiPost('/events', payload)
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
      await apiDelete(`/events/${event.id}`)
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
        title={isEdit ? 'Edytuj wydarzenie' : 'Nowe wydarzenie'}
        onClose={onClose}
      >
        <form className="space-y-3" onSubmit={submit} noValidate>
          {isSeries && (
            <p className="rounded-lg bg-secondary px-3 py-2 text-sm text-primary">
              Zmiana dotyczy tylko tego terminu
            </p>
          )}
          <Field label="Tytuł">
            <input className={INPUT_CLASS} value={form.title} onChange={set('title')} autoFocus />
          </Field>
          <Field label="Rodzaj">
            <select className={INPUT_CLASS} value={form.kind} onChange={set('kind')}>
              {Object.entries(EVENT_KINDS).map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Początek">
              <input
                type="datetime-local"
                className={INPUT_CLASS}
                value={form.start}
                onChange={set('start')}
              />
            </Field>
            <Field label="Koniec">
              <input
                type="datetime-local"
                className={INPUT_CLASS}
                value={form.end}
                onChange={set('end')}
              />
            </Field>
          </div>
          <Field label="Miejsce">
            <input className={INPUT_CLASS} value={form.location} onChange={set('location')} />
          </Field>
          <Field label="Opis">
            <textarea
              rows={3}
              className={INPUT_CLASS}
              value={form.description}
              onChange={set('description')}
            />
          </Field>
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
                  {isSeries ? 'Odwołaj ten termin' : 'Usuń'}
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
        title={isSeries ? 'Odwołać ten termin zajęć?' : 'Usunąć wydarzenie?'}
        description={isSeries ? null : 'Tej operacji nie można cofnąć.'}
        confirmLabel={isSeries ? 'Odwołaj termin' : 'Usuń'}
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
