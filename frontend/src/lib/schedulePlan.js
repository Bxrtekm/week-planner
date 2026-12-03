// Karta propozycji planu (`schedule_plan`): wiersze bloków i lista „nie mieści się”.
import { WEEKDAY_NAMES, formatTime, parseLocalDate, parseLocalDateTime } from './dates.js'

export function shortDay(value) {
  const day = parseLocalDate(value)
  return `${WEEKDAY_NAMES[(day.getDay() + 6) % 7].short} ${day.getDate()}.${day.getMonth() + 1}`
}

export function planRows(payload) {
  return (payload?.items ?? []).map((item) => {
    const range = `${formatTime(parseLocalDateTime(item.start))}–${formatTime(
      parseLocalDateTime(item.end),
    )}`
    return {
      time: payload.mode === 'catch_up' ? `${shortDay(item.start)}, ${range}` : range,
      title: item.title,
      afterDeadline: Boolean(item.after_deadline),
    }
  })
}

// Powód z backendu ma postać „nie mieści się dziś (180 min)”.
const REASON = /^(.*) \((\d+ min)\)$/

export function unplacedText(payload) {
  const unplaced = payload?.unplaced ?? []
  if (unplaced.length === 0) return null
  const parts = unplaced.map((item) => item.reason.match(REASON))
  const heading = parts[0]?.[1] ?? 'nie mieści się'
  const list = unplaced
    .map((item, index) => (parts[index] ? `${item.title} (${parts[index][2]})` : item.title))
    .join(', ')
  const capitalized = heading.charAt(0).toUpperCase() + heading.slice(1)
  return `${capitalized}: ${list} — podziel je na mniejsze zadania`
}

// Zadanie do zrobienia, którego blok w kalendarzu już minął.
export function hasMissedTasks(tasks, now) {
  return tasks.some(
    (task) =>
      task.status === 'todo' &&
      task.scheduled_end != null &&
      parseLocalDateTime(task.scheduled_end) < now,
  )
}
