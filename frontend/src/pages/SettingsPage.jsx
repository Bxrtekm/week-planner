import { useEffect, useState } from 'react'
import { Button, Card, Field, INPUT_CLASS } from '../components/ui.jsx'
import { apiGet, apiPut } from '../lib/api.js'
import { assistantStatusText } from '../lib/assistantStatus.js'
import { fromPreferences, toPayload, validatePreferences } from '../lib/preferences.js'

const SAVED = 'Zapisano preferencje.'

// Stan asystenta tylko do odczytu: klucz Gemini jest wbudowany przy pakowaniu.
function AssistantStatus() {
  const [status, setStatus] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    apiGet('/assistant')
      .then(setStatus)
      .catch((e) => setError(e.message))
  }, [])

  return (
    <section className="mt-8">
      <h2 className="mb-1 text-lg font-semibold">Asystent AI</h2>
      {error ? (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      ) : (
        <p className="text-sm text-muted">
          {status ? assistantStatusText(status) : 'Wczytywanie…'}
        </p>
      )}
    </section>
  )
}

function TimeRange({ label, form, start, end, onChange }) {
  return (
    <Field label={label}>
      <div className="flex items-center gap-2">
        <input
          type="time"
          aria-label={`${label} — od`}
          className={INPUT_CLASS}
          value={form[start]}
          onChange={onChange(start)}
        />
        <span className="text-muted">–</span>
        <input
          type="time"
          aria-label={`${label} — do`}
          className={INPUT_CLASS}
          value={form[end]}
          onChange={onChange(end)}
        />
      </div>
    </Field>
  )
}

export default function SettingsPage() {
  const [form, setForm] = useState(null)
  const [error, setError] = useState(null)
  const [message, setMessage] = useState(null)
  const [pending, setPending] = useState(false)

  useEffect(() => {
    apiGet('/preferences')
      .then((preferences) => setForm(fromPreferences(preferences)))
      .catch((e) => setError(e.message))
  }, [])

  const set = (name) => (e) => {
    setForm({ ...form, [name]: e.target.value })
    setMessage(null)
  }

  const submit = async (e) => {
    e.preventDefault()
    const problem = validatePreferences(form)
    setError(problem)
    setMessage(null)
    if (problem) return
    setPending(true)
    try {
      setForm(fromPreferences(await apiPut('/preferences', toPayload(form))))
      setMessage(SAVED)
    } catch (err) {
      setError(err.message)
    } finally {
      setPending(false)
    }
  }

  return (
    <Card>
      <h1 className="mb-4 text-xl font-semibold">Ustawienia</h1>
      <h2 className="mb-1 text-lg font-semibold">Planowanie</h2>
      <p className="mb-4 text-sm text-muted">
        „Zaplanuj dzień” i „Nie zdążyłem” układają zadania tylko w godzinach nauki i
        zostawiają przerwę przed zajęciami, wydarzeniami i innymi zadaniami oraz po nich.
      </p>
      {form === null ? (
        !error && <p className="text-sm text-muted">Wczytywanie…</p>
      ) : (
        <form className="grid max-w-xl gap-4" onSubmit={submit} noValidate>
          <TimeRange
            label="Godziny nauki w dni robocze"
            form={form}
            start="weekday_start"
            end="weekday_end"
            onChange={set}
          />
          <TimeRange
            label="Godziny nauki w weekend"
            form={form}
            start="weekend_start"
            end="weekend_end"
            onChange={set}
          />
          <Field label="Przerwa między blokami (min)">
            <input
              type="number"
              min="0"
              max="120"
              step="5"
              className={`${INPUT_CLASS} block max-w-32`}
              value={form.break_minutes}
              onChange={set('break_minutes')}
            />
          </Field>
          <div>
            <Button type="submit" disabled={pending}>
              Zapisz
            </Button>
          </div>
        </form>
      )}
      {error && (
        <p role="alert" className="mt-3 text-sm text-red-600">
          {error}
        </p>
      )}
      {message && (
        <p role="status" className="mt-3 rounded-lg bg-secondary px-3 py-2 text-sm text-primary">
          {message}
        </p>
      )}
      <AssistantStatus />
    </Card>
  )
}
