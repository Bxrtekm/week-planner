import { useState } from 'react'
import { Button, Field, INPUT_CLASS, Modal } from '../ui.jsx'
import { WEEKDAY_NAMES } from '../../lib/dates.js'
import { saveErrorMessage } from '../../lib/forms.js'
import { CLASS_FORMS, CLASS_WEEKS } from '../../lib/labels.js'
import { shortTime } from '../../lib/timetable.js'

const toForm = (item) => ({
  subject: item?.subject ?? '',
  form: item?.form ?? 'lecture',
  weekday: String(item?.weekday ?? 0),
  start_time: shortTime(item?.start_time) || '08:00',
  end_time: shortTime(item?.end_time) || '09:30',
  weeks: item?.weeks ?? 'AB',
  room: item?.room ?? '',
  lecturer: item?.lecturer ?? '',
})

// `item` (obiekt z API) = edycja; `onSubmit(payload)` rzuca wyjątek przy błędzie API.
export default function ClassFormModal({ item, onClose, onSubmit }) {
  const [form, setForm] = useState(() => toForm(item))
  const [errors, setErrors] = useState([])
  const [pending, setPending] = useState(false)
  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    const problems = []
    if (form.subject.trim() === '') problems.push('Przedmiot jest wymagany')
    if (!form.start_time || !form.end_time || form.end_time <= form.start_time) {
      problems.push('Koniec musi być po początku')
    }
    setErrors(problems)
    if (problems.length > 0) return
    const payload = {
      subject: form.subject.trim(),
      form: form.form,
      weekday: Number(form.weekday),
      start_time: `${form.start_time}:00`,
      end_time: `${form.end_time}:00`,
      weeks: form.weeks,
      room: form.room.trim() || null,
      lecturer: form.lecturer.trim() || null,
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
    <Modal open title={item ? 'Edytuj zajęcia' : 'Nowe zajęcia'} onClose={onClose}>
      <form className="space-y-3" onSubmit={submit} noValidate>
        <Field label="Przedmiot">
          <input
            className={INPUT_CLASS}
            value={form.subject}
            onChange={set('subject')}
            autoFocus
          />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Forma">
            <select className={INPUT_CLASS} value={form.form} onChange={set('form')}>
              {Object.entries(CLASS_FORMS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Dzień tygodnia">
            <select className={INPUT_CLASS} value={form.weekday} onChange={set('weekday')}>
              {WEEKDAY_NAMES.map((day, index) => (
                <option key={day.short} value={index}>
                  {day.full}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Początek">
            <input
              type="time"
              className={INPUT_CLASS}
              value={form.start_time}
              onChange={set('start_time')}
            />
          </Field>
          <Field label="Koniec">
            <input
              type="time"
              className={INPUT_CLASS}
              value={form.end_time}
              onChange={set('end_time')}
            />
          </Field>
          <Field label="Tydzień">
            <select className={INPUT_CLASS} value={form.weeks} onChange={set('weeks')}>
              {Object.entries(CLASS_WEEKS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Sala">
            <input className={INPUT_CLASS} value={form.room} onChange={set('room')} />
          </Field>
        </div>
        <Field label="Prowadzący">
          <input className={INPUT_CLASS} value={form.lecturer} onChange={set('lecturer')} />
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
