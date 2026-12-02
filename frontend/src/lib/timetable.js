import { WEEKDAY_NAMES, parseLocalDate } from './dates.js'

const NEXT_LABEL = { A: 'B', B: 'off', off: 'A' }

export const CLASS_FORM_LABELS = {
  lecture: 'wykład',
  exercises: 'ćwiczenia',
  lab: 'laboratorium',
  seminar: 'seminarium',
  other: 'inne',
}

export const CLASS_WEEKS_LABELS = { A: 'A', B: 'B', AB: 'A i B' }

export const nextWeekLabel = (label) => NEXT_LABEL[label]

export function describeException(exc) {
  if (exc.kind === 'swap') {
    const day = WEEKDAY_NAMES[exc.swap_weekday].full.toLowerCase()
    return `zajęcia jak w ${day}, tydzień ${exc.swap_week_label}`
  }
  return 'dzień wolny'
}

// `YYYY-MM-DD` -> `DD.MM.YYYY`
export function formatDate(value) {
  const date = parseLocalDate(value)
  const pad = (n) => String(n).padStart(2, '0')
  return `${pad(date.getDate())}.${pad(date.getMonth() + 1)}.${date.getFullYear()}`
}

export function formatOccurrences(count, endDate) {
  return `W kalendarzu jest ${count} terminów zajęć do ${formatDate(endDate)}`
}

// `HH:MM:SS` -> `HH:MM`
export const shortTime = (value) => (value ? value.slice(0, 5) : '')
