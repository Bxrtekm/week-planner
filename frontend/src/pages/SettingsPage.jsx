import { useEffect, useState } from 'react'
import { Button, Card, Field, INPUT_CLASS } from '../components/ui.jsx'
import { apiGet, apiPut } from '../lib/api.js'
import { assistantStatusText } from '../lib/assistantStatus.js'
import { saveErrorMessage } from '../lib/forms.js'
import { THEMES, pageTheme } from '../lib/theme.js'
import { fromPreferences, toPayload, validatePreferences } from '../lib/preferences.js'

const SAVED = 'Zapisano preferencje.'

// Motyw działa od razu i zapisuje się osobno od godzin nauki.
function ThemeSection() {
  const [theme, setTheme] = useState(() => pageTheme().current())
  const [error, setError] = useState(null)
  const [pending, setPending] = useState(false)

  const show = (value) => {
    pageTheme().apply(value)
    setTheme(value)
  }

  const choose = async (value) => {
    if (value === theme) return
    const previous = theme
    show(value)
    setError(null)
    setPending(true)
    try {
      await apiPut('/preferences/theme', { theme: value })
    } catch (e) {
      show(previous)
      setError(saveErrorMessage(e))
    } finally {
      setPending(false)
    }
  }

  return (
    <section className="mb-8">
      <h2 className="mb-1 text-lg font-semibold">Wygląd</h2>
      <p className="mb-3 text-sm text-muted">
        „Systemowy” przejmuje jasny albo ciemny motyw z ustawień komputera.
      </p>
      <div role="group" aria-label="Motyw" className="inline-flex gap-1 rounded-lg border border-border p-1">
        {THEMES.map(({ value, label }) => (
          <button
            key={value}
            type="button"
            aria-pressed={theme === value}
            disabled={pending}
            onClick={() => choose(value)}
            className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
              theme === value
                ? 'bg-secondary text-accent'
                : 'text-muted hover:text-foreground'
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      {error && (
        <p role="alert" className="mt-3 text-sm text-danger">
          {error}
        </p>
      )}
    </section>
  )
}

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
        <p role="alert" className="text-sm text-danger">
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
      <ThemeSection />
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
        <p role="alert" className="mt-3 text-sm text-danger">
          {error}
        </p>
      )}
      {message && (
        <p role="status" className="mt-3 rounded-lg bg-secondary px-3 py-2 text-sm text-accent">
          {message}
        </p>
      )}
      <AssistantStatus />
    </Card>
  )
}
