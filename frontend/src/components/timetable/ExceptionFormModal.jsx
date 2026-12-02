import { useState } from 'react'
import { Button, Field, INPUT_CLASS, Modal } from '../ui.jsx'
import { WEEKDAY_NAMES } from '../../lib/dates.js'
import { saveErrorMessage } from '../../lib/forms.js'
import { EXCEPTION_KINDS } from '../../lib/labels.js'

// `item` = edycja istniejącego wyjątku (np. w szkicu ze zdjęć);
// `onSubmit(payload)` rzuca wyjątek przy błędzie API.
export default function ExceptionFormModal({ semester, item, onClose, onSubmit }) {
  const [form, setForm] = useState(() => ({
    date: item?.date ?? '',
    kind: item?.kind ?? 'day_off',
    swap_weekday: String(item?.swap_weekday ?? 0),
    swap_week_label: item?.swap_week_label ?? 'A',
    note: item?.note ?? '',
  }))
  const [errors, setErrors] = useState([])
  const [pending, setPending] = useState(false)
  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    const problems = []
    if (!form.date) problems.push('Data jest wymagana')
    else if (
      semester?.start_date &&
      semester?.end_date &&
      (form.date < semester.start_date || form.date > semester.end_date)
    ) {
      problems.push('Data musi być w zakresie semestru')
    }
    setErrors(problems)
    if (problems.length > 0) return
    const payload = { date: form.date, kind: form.kind, note: form.note.trim() || null }
    if (form.kind === 'swap') {
      payload.swap_weekday = Number(form.swap_weekday)
      payload.swap_week_label = form.swap_week_label
    }
    setPending(true)
    try {
      await onSubmit(payload)
    } catch (error) {
      setErrors([saveErrorMessage(error)])
      setPending(false)
      return
    }
    onClose()
  }

  return (
    <Modal open title={item ? 'Edytuj wyjątek' : 'Nowy wyjątek'} onClose={onClose}>
      <form className="space-y-3" onSubmit={submit} noValidate>
        <Field label="Data">
          <input
            type="date"
            className={INPUT_CLASS}
            value={form.date}
            onChange={set('date')}
            autoFocus
          />
        </Field>
        <Field label="Rodzaj">
          <select className={INPUT_CLASS} value={form.kind} onChange={set('kind')}>
            {Object.entries(EXCEPTION_KINDS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        {form.kind === 'swap' && (
          <div className="grid grid-cols-2 gap-3">
            <Field label="Dzień tygodnia">
              <select
                className={INPUT_CLASS}
                value={form.swap_weekday}
                onChange={set('swap_weekday')}
              >
                {WEEKDAY_NAMES.map((day, index) => (
                  <option key={day.short} value={index}>
                    {day.full}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Tydzień">
              <select
                className={INPUT_CLASS}
                value={form.swap_week_label}
                onChange={set('swap_week_label')}
              >
                <option value="A">A</option>
                <option value="B">B</option>
              </select>
            </Field>
          </div>
        )}
        <Field label="Opis">
          <input className={INPUT_CLASS} value={form.note} onChange={set('note')} />
        </Field>
        {errors.length > 0 && (
          <ul role="alert" className="space-y-1 text-sm text-red-600">
            {errors.map((message) => (
              <li key={message}>{message}</li>
            ))}
          </ul>
        )}
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={onClose} disabled={pending}>
            Anuluj
          </Button>
          <Button type="submit" disabled={pending}>
            Zapisz
          </Button>
        </div>
      </form>
    </Modal>
  )
}
