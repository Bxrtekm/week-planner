import { useCallback, useEffect, useState } from 'react'
import { Button } from '../components/ui.jsx'
import SemesterSection from '../components/timetable/SemesterSection.jsx'
import WeeksSection from '../components/timetable/WeeksSection.jsx'
import ExceptionsSection from '../components/timetable/ExceptionsSection.jsx'
import ClassesSection from '../components/timetable/ClassesSection.jsx'
import ImportPhotosModal from '../components/timetable/ImportPhotosModal.jsx'
import ImportReview from '../components/timetable/ImportReview.jsx'
import { apiDelete, apiGet, apiPatch, apiPost, apiPut } from '../lib/api.js'
import { saveErrorMessage } from '../lib/forms.js'
import { formatOccurrences } from '../lib/timetable.js'

async function fetchAll() {
  const semester = await apiGet('/semester')
  if (semester === null) return { semester, weeks: [], exceptions: [], classes: [] }
  const [weeks, exceptions, classes] = await Promise.all([
    apiGet('/semester/weeks'),
    apiGet('/semester/exceptions'),
    apiGet('/semester/classes'),
  ])
  return { semester, weeks, exceptions, classes }
}

export default function TimetablePage() {
  const [loaded, setLoaded] = useState(false)
  const [loadError, setLoadError] = useState(null)
  const [semester, setSemester] = useState(null)
  const [weeks, setWeeks] = useState([])
  const [exceptions, setExceptions] = useState([])
  const [classes, setClasses] = useState([])
  const [message, setMessage] = useState(null)
  const [errors, setErrors] = useState({})
  const [pending, setPending] = useState(false)
  const [importOpen, setImportOpen] = useState(false)
  // Szkic ze zdjęć do zatwierdzenia: `{ proposal_id, draft }` albo `null`
  const [review, setReview] = useState(null)

  const apply = useCallback((data) => {
    setSemester(data.semester)
    setWeeks(data.weeks)
    setExceptions(data.exceptions)
    setClasses(data.classes)
  }, [])

  useEffect(() => {
    let cancelled = false
    fetchAll()
      .then((data) => {
        if (!cancelled) apply(data)
      })
      .catch((error) => {
        if (cancelled) return
        setLoadError(
          error instanceof TypeError
            ? 'Brak połączenia z aplikacją'
            : `Nie udało się wczytać planu zajęć: ${error.message}`,
        )
      })
      .finally(() => {
        if (!cancelled) setLoaded(true)
      })
    return () => {
      cancelled = true
    }
  }, [apply])

  // Wykonuje mutację; wynik `{occurrences}` daje komunikat. Błąd trafia do sekcji
  // albo (`rethrow`) do okna formularza, które go wyświetla.
  const mutate = async (section, action, { rethrow = false } = {}) => {
    setPending(true)
    setErrors((prev) => ({ ...prev, [section]: null }))
    try {
      const result = await action()
      const data = await fetchAll()
      apply(data)
      setMessage(formatOccurrences(result.occurrences, data.semester.end_date))
    } catch (error) {
      if (rethrow) throw error
      setErrors((prev) => ({ ...prev, [section]: saveErrorMessage(error) }))
    } finally {
      setPending(false)
    }
  }

  const startReview = (result) => {
    setImportOpen(false)
    setMessage(null)
    setReview(result)
  }

  // Po zatwierdzeniu szkicu: powrót do zwykłego widoku z nowym planem.
  const finishImport = async (occurrences) => {
    setReview(null)
    try {
      const data = await fetchAll()
      apply(data)
      setLoadError(null)
      setErrors({})
      setMessage(formatOccurrences(occurrences, data.semester.end_date))
    } catch (error) {
      setLoadError(
        error instanceof TypeError
          ? 'Brak połączenia z aplikacją'
          : `Nie udało się wczytać planu zajęć: ${error.message}`,
      )
    }
  }

  if (!loaded) return <p className="text-muted">Wczytywanie…</p>

  const noSemester = semester === null
  const semesterKey = semester
    ? `${semester.id}:${semester.name}:${semester.start_date}:${semester.end_date}`
    : 'new'

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Plan zajęć</h1>
        <Button
          variant="outline"
          disabled={pending || review !== null}
          onClick={() => setImportOpen(true)}
        >
          📷 Wczytaj ze zdjęć
        </Button>
      </div>
      {loadError && (
        <p role="alert" className="text-sm text-red-600">
          {loadError}
        </p>
      )}
      {message && (
        <p role="status" className="rounded-lg bg-secondary px-3 py-2 text-sm text-primary">
          {message}
        </p>
      )}
      {importOpen && (
        <ImportPhotosModal onClose={() => setImportOpen(false)} onRead={startReview} />
      )}
      {review ? (
        <ImportReview
          key={review.proposal_id}
          proposalId={review.proposal_id}
          draft={review.draft}
          onCancel={() => setReview(null)}
          onApplied={finishImport}
        />
      ) : (
        <>
          <SemesterSection
            key={semesterKey}
            semester={semester}
            pending={pending}
            error={errors.semester}
            onSave={(body) => mutate('semester', () => apiPut('/semester', body))}
          />
          <WeeksSection
            weeks={weeks}
            disabled={noSemester}
            pending={pending}
            error={errors.weeks}
            onChange={(weekStart, label) =>
              mutate('weeks', () => apiPatch(`/semester/weeks/${weekStart}`, { label }))
            }
          />
          <ExceptionsSection
            semester={semester}
            exceptions={exceptions}
            disabled={noSemester}
            pending={pending}
            error={errors.exceptions}
            onCreate={(body) =>
              mutate('exceptions', () => apiPost('/semester/exceptions', body), { rethrow: true })
            }
            onDelete={(exc) =>
              mutate('exceptions', () => apiDelete(`/semester/exceptions/${exc.id}`))
            }
          />
          <ClassesSection
            classes={classes}
            disabled={noSemester}
            pending={pending}
            error={errors.classes}
            onCreate={(body) =>
              mutate('classes', () => apiPost('/semester/classes', body), { rethrow: true })
            }
            onUpdate={(id, body) =>
              mutate('classes', () => apiPatch(`/semester/classes/${id}`, body), { rethrow: true })
            }
            onDelete={(item) => mutate('classes', () => apiDelete(`/semester/classes/${item.id}`))}
          />
        </>
      )}
    </div>
  )
}
