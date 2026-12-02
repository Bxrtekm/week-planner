import { useState } from 'react'
import { Button, Field, INPUT_CLASS, Modal } from '../ui.jsx'
import { apiPost } from '../../lib/api.js'
import { IMAGE_ACCEPT, validateImportFile } from '../../lib/importDraft.js'

const FIELDS = [
  { name: 'week_a', label: 'Plan tygodnia A' },
  { name: 'week_b', label: 'Plan tygodnia B' },
  { name: 'calendar', label: 'Kalendarz akademicki' },
]
const MISSING_WEEK_A = 'Dodaj zdjęcie planu tygodnia A'

const requestErrorMessage = (error) =>
  error instanceof TypeError ? 'Brak połączenia z aplikacją' : error.message

// `onRead({proposal_id, draft})` po udanym odczycie zdjęć.
export default function ImportPhotosModal({ onClose, onRead }) {
  const [files, setFiles] = useState({})
  const [fieldErrors, setFieldErrors] = useState({})
  const [error, setError] = useState(null)
  const [pending, setPending] = useState(false)

  const choose = (name) => (e) => {
    const file = e.target.files?.[0] ?? null
    const problem = file ? validateImportFile(file) : null
    setFieldErrors((prev) => ({ ...prev, [name]: problem }))
    setFiles((prev) => ({ ...prev, [name]: problem ? null : file }))
    setError(null)
  }

  const submit = async (e) => {
    e.preventDefault()
    // Błędny plik w którymkolwiek polu blokuje odczyt (komunikat jest przy polu).
    if (Object.values(fieldErrors).some(Boolean)) return
    if (!files.week_a) {
      setError(MISSING_WEEK_A)
      return
    }
    const body = new FormData()
    for (const { name } of FIELDS) {
      if (files[name]) body.append(name, files[name])
    }
    setPending(true)
    setError(null)
    try {
      const result = await apiPost('/timetable-import', body)
      onRead(result)
    } catch (err) {
      setError(requestErrorMessage(err))
      setPending(false)
    }
  }

  // W trakcie odczytu okna nie da się zamknąć, żeby szkic nie przepadł.
  const close = () => {
    if (!pending) onClose()
  }

  return (
    <Modal open title="Wczytaj plan zajęć ze zdjęć" onClose={close}>
      <form className="space-y-3" onSubmit={submit} noValidate>
        <p className="text-sm text-muted">
          Plan tygodnia A jest wymagany, pozostałe zdjęcia są opcjonalne. JPG, PNG albo
          WebP, do 5 MB każde.
        </p>
        {FIELDS.map(({ name, label }) => (
          <div key={name}>
            <Field label={label}>
              <input
                type="file"
                accept={IMAGE_ACCEPT}
                className={INPUT_CLASS}
                onChange={choose(name)}
                disabled={pending}
              />
            </Field>
            {fieldErrors[name] && (
              <p role="alert" className="mt-1 text-sm text-red-600">
                {fieldErrors[name]}
              </p>
            )}
          </div>
        ))}
        {pending && (
          <p role="status" className="text-sm text-primary">
            Odczytuję zdjęcia… to może potrwać kilkanaście sekund
          </p>
        )}
        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={close} disabled={pending}>
            Anuluj
          </Button>
          <Button type="submit" disabled={pending}>
            Odczytaj
          </Button>
        </div>
      </form>
    </Modal>
  )
}
