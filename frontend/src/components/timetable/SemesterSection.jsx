import { useState } from 'react'
import { Button, Card, Field, INPUT_CLASS } from '../ui.jsx'

const NAME_REQUIRED = 'Nazwa semestru jest wymagana'
const DATES_REQUIRED = 'Podaj pierwszy i ostatni dzień zajęć'
const END_AFTER_START = 'Ostatni dzień musi być po pierwszym'

export default function SemesterSection({ semester, onSave, error, pending }) {
  const [form, setForm] = useState({
    name: semester?.name ?? '',
    start_date: semester?.start_date ?? '',
    end_date: semester?.end_date ?? '',
  })
  const [localError, setLocalError] = useState(null)
  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value })

  const submit = (e) => {
    e.preventDefault()
    let problem = null
    if (form.name.trim() === '') problem = NAME_REQUIRED
    else if (!form.start_date || !form.end_date) problem = DATES_REQUIRED
    else if (form.end_date <= form.start_date) problem = END_AFTER_START
    setLocalError(problem)
    if (problem) return
    onSave({ ...form, name: form.name.trim() })
  }

  return (
    <Card>
      <h2 className="mb-3 text-lg font-semibold">1. Semestr</h2>
      <form className="grid gap-3 sm:grid-cols-4 sm:items-end" onSubmit={submit} noValidate>
        <Field label="Nazwa">
          <input className={INPUT_CLASS} value={form.name} onChange={set('name')} />
        </Field>
        <Field label="Pierwszy dzień zajęć">
          <input
            type="date"
            className={INPUT_CLASS}
            value={form.start_date}
            onChange={set('start_date')}
          />
        </Field>
        <Field label="Ostatni dzień zajęć">
          <input
            type="date"
            className={INPUT_CLASS}
            value={form.end_date}
            onChange={set('end_date')}
          />
        </Field>
        <Button type="submit" disabled={pending}>
          Zapisz semestr
        </Button>
      </form>
      {(localError || error) && (
        <p role="alert" className="mt-3 text-sm text-red-600">
          {localError ?? error}
        </p>
      )}
    </Card>
  )
}
