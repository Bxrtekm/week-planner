// Szkic planu zajęć odczytany ze zdjęć: walidacja plików i zamiana szkicu na postać
// do edycji (godziny `HH:MM`, puste teksty `''`) i z powrotem na treść dla API.
import { CLASS_FORMS, CLASS_WEEKS, EXCEPTION_KINDS, WEEK_LABELS } from './labels.js'

export const MAX_IMAGE_BYTES = 5 * 1024 * 1024
export const WRONG_TYPE_MESSAGE = 'Dozwolone formaty: JPG, PNG, WebP'
export const TOO_LARGE_MESSAGE = 'Zdjęcie jest większe niż 5 MB'
export const IMAGE_ACCEPT = 'image/jpeg,image/png,image/webp'

const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const IMAGE_EXTENSION = /\.(jpe?g|png|webp)$/i

export function validateImportFile(file) {
  // Część systemów nie podaje typu MIME; wtedy decyduje rozszerzenie.
  const known = file.type ? IMAGE_TYPES.includes(file.type) : IMAGE_EXTENSION.test(file.name)
  if (!known) return WRONG_TYPE_MESSAGE
  if (file.size > MAX_IMAGE_BYTES) return TOO_LARGE_MESSAGE
  return null
}

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/
const TIME_PATTERN = /^\d{2}:\d{2}(:\d{2})?$/

export const isIsoDate = (value) => typeof value === 'string' && DATE_PATTERN.test(value)

const dateOrEmpty = (value) => (isIsoDate(value) ? value : '')
const timeOrEmpty = (value) =>
  typeof value === 'string' && TIME_PATTERN.test(value) ? value.slice(0, 5) : ''
const textOrEmpty = (value) => (typeof value === 'string' ? value : '')
const oneOf = (labels, value) => (Object.hasOwn(labels, value) ? value : null)
const weekday = (value) => (Number.isInteger(value) && value >= 0 && value <= 6 ? value : null)

// Wyjątek (ze szkicu albo z formularza) -> stan edycji.
export const exceptionToForm = (exc) => ({
  date: dateOrEmpty(exc.date),
  kind: oneOf(EXCEPTION_KINDS, exc.kind),
  swap_weekday: weekday(exc.swap_weekday),
  swap_week_label: oneOf({ A: 'A', B: 'B' }, exc.swap_week_label),
  note: textOrEmpty(exc.note),
  uncertain: exc.uncertain === true,
})

// Zajęcia (ze szkicu albo z formularza) -> stan edycji.
export const classToForm = (item) => ({
  subject: textOrEmpty(item.subject),
  form: oneOf(CLASS_FORMS, item.form),
  weekday: weekday(item.weekday),
  start_time: timeOrEmpty(item.start_time),
  end_time: timeOrEmpty(item.end_time),
  weeks: oneOf(CLASS_WEEKS, item.weeks) ?? 'AB',
  room: textOrEmpty(item.room),
  lecturer: textOrEmpty(item.lecturer),
  uncertain: item.uncertain === true,
})

// Szkic z API -> stan edycji. Wartości, których kontrolki nie pokażą (np. godzina
// „ok. 8”), stają się puste; pozycja i tak ma ⚠, a opis zostaje w `warnings`.
export function draftToForm(draft) {
  const semester = draft.semester ?? {}
  return {
    semester: {
      name: textOrEmpty(semester.name),
      start_date: dateOrEmpty(semester.start_date),
      end_date: dateOrEmpty(semester.end_date),
    },
    week_labels: (draft.week_labels ?? []).map((week) => ({
      week_start: week.week_start,
      label: oneOf(WEEK_LABELS, week.label),
      uncertain: week.uncertain === true,
    })),
    exceptions: (draft.exceptions ?? []).map(exceptionToForm),
    classes: (draft.classes ?? []).map(classToForm),
    warnings: Array.isArray(draft.warnings) ? draft.warnings : [],
  }
}

const emptyToNull = (value) => {
  if (value === undefined || value === null) return null
  if (typeof value !== 'string') return value
  const trimmed = value.trim()
  return trimmed === '' ? null : trimmed
}

// `HH:MM` -> `HH:MM:SS`; `HH:MM:SS` bez zmian; puste -> `null`.
const toApiTime = (value) => {
  const text = emptyToNull(value)
  return typeof text === 'string' && /^\d{2}:\d{2}$/.test(text) ? `${text}:00` : text
}

// Stan edycji -> treść `POST /api/proposals/{id}/apply` (bez `uncertain` i `warnings`).
export function draftToPayload(draft) {
  const { semester } = draft
  return {
    semester: {
      name: emptyToNull(semester.name),
      start_date: emptyToNull(semester.start_date),
      end_date: emptyToNull(semester.end_date),
    },
    week_labels: draft.week_labels.map((week) => ({
      week_start: emptyToNull(week.week_start),
      label: emptyToNull(week.label),
    })),
    exceptions: draft.exceptions.map((exc) => ({
      date: emptyToNull(exc.date),
      kind: emptyToNull(exc.kind),
      swap_weekday: emptyToNull(exc.swap_weekday),
      swap_week_label: emptyToNull(exc.swap_week_label),
      note: emptyToNull(exc.note),
    })),
    classes: draft.classes.map((item) => ({
      subject: emptyToNull(item.subject),
      form: emptyToNull(item.form),
      weekday: emptyToNull(item.weekday),
      start_time: toApiTime(item.start_time),
      end_time: toApiTime(item.end_time),
      weeks: emptyToNull(item.weeks),
      room: emptyToNull(item.room),
      lecturer: emptyToNull(item.lecturer),
    })),
  }
}

// Semestr, którego nie da się zapisać: bez nazwy, bez dat albo koniec przed początkiem.
export function semesterIncomplete(semester) {
  const name = typeof semester?.name === 'string' ? semester.name.trim() : ''
  const start = semester?.start_date
  const end = semester?.end_date
  if (!name || !isIsoDate(start) || !isIsoDate(end)) return true
  return end < start
}

// Liczba pozycji ⚠ do sprawdzenia (niepełny semestr liczy się jako jedna).
export function draftWarnings(draft) {
  const items = [
    ...(draft.week_labels ?? []),
    ...(draft.exceptions ?? []),
    ...(draft.classes ?? []),
  ]
  const flagged = items.filter((item) => item.uncertain === true).length
  return flagged + (semesterIncomplete(draft.semester) ? 1 : 0)
}
