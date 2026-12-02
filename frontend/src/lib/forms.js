import { parseLocalDateTime, toLocalDateTimeString } from './dates.js'

const TITLE_REQUIRED = 'Tytuł jest wymagany'
const END_AFTER_START = 'Koniec musi być po początku'
const ESTIMATE_POSITIVE = 'Szacowany czas musi być większy od zera'
const END_OR_ESTIMATE = 'Podaj koniec albo szacowany czas'

// Wartości pól datetime-local mają postać `YYYY-MM-DDTHH:MM`.
const toInputValue = (value) => (value ? value.slice(0, 16) : '')
const toApiDateTime = (value) => toLocalDateTimeString(parseLocalDateTime(value))
const textOrNull = (value) => {
  const trimmed = (value ?? '').trim()
  return trimmed === '' ? null : trimmed
}
const isBlank = (value) => value === '' || value == null

function estimateMinutes(form) {
  return isBlank(form.estimated_minutes) ? null : Number(form.estimated_minutes)
}

export function emptyEventForm(start) {
  const first = start ?? new Date()
  const begin = new Date(first.getFullYear(), first.getMonth(), first.getDate(), 9, 0)
  const end = new Date(begin.getTime() + 60 * 60 * 1000)
  return {
    title: '',
    kind: 'other',
    start: toLocalDateTimeString(begin).slice(0, 16),
    end: toLocalDateTimeString(end).slice(0, 16),
    location: '',
    description: '',
  }
}

export function eventToForm(event) {
  return {
    title: event.title,
    kind: event.kind,
    start: toInputValue(event.start),
    end: toInputValue(event.end),
    location: event.location ?? '',
    description: event.description ?? '',
  }
}

export function validateEventForm(form) {
  const errors = []
  if (form.title.trim() === '') errors.push(TITLE_REQUIRED)
  if (!form.start || !form.end || parseLocalDateTime(form.end) <= parseLocalDateTime(form.start)) {
    errors.push(END_AFTER_START)
  }
  return errors
}

export function eventFormToPayload(form) {
  return {
    title: form.title.trim(),
    kind: form.kind,
    start: toApiDateTime(form.start),
    end: toApiDateTime(form.end),
    location: textOrNull(form.location),
    description: textOrNull(form.description),
  }
}

export function emptyTaskForm() {
  return {
    title: '',
    description: '',
    deadline: '',
    priority: 'medium',
    estimated_minutes: '',
    status: 'todo',
    scheduled_start: '',
    scheduled_end: '',
  }
}

export function taskToForm(task) {
  return {
    title: task.title,
    description: task.description ?? '',
    deadline: toInputValue(task.deadline),
    priority: task.priority,
    estimated_minutes: task.estimated_minutes ?? '',
    status: task.status,
    scheduled_start: toInputValue(task.scheduled_start),
    scheduled_end: toInputValue(task.scheduled_end),
  }
}

export function validateTaskForm(form) {
  const errors = []
  if (form.title.trim() === '') errors.push(TITLE_REQUIRED)
  const minutes = estimateMinutes(form)
  if (minutes !== null && !(minutes > 0)) errors.push(ESTIMATE_POSITIVE)
  if (form.scheduled_start) {
    if (form.scheduled_end) {
      const start = parseLocalDateTime(form.scheduled_start)
      if (parseLocalDateTime(form.scheduled_end) <= start) errors.push(END_AFTER_START)
    } else if (!(minutes > 0)) {
      errors.push(END_OR_ESTIMATE)
    }
  }
  return errors
}

export function taskFormToPayload(form) {
  const minutes = estimateMinutes(form)
  let scheduledStart = null
  let scheduledEnd = null
  if (form.scheduled_start) {
    const start = parseLocalDateTime(form.scheduled_start)
    const end = form.scheduled_end
      ? parseLocalDateTime(form.scheduled_end)
      : new Date(start.getTime() + (minutes ?? 0) * 60 * 1000)
    scheduledStart = toLocalDateTimeString(start)
    scheduledEnd = toLocalDateTimeString(end)
  }
  return {
    title: form.title.trim(),
    description: textOrNull(form.description),
    deadline: form.deadline ? toApiDateTime(form.deadline) : null,
    priority: form.priority,
    estimated_minutes: minutes,
    status: form.status,
    scheduled_start: scheduledStart,
    scheduled_end: scheduledEnd,
  }
}

// Komunikat błędu zapisu; brak backendu to `TypeError` z fetch.
export function saveErrorMessage(error) {
  const reason = error instanceof TypeError ? 'Brak połączenia z aplikacją' : error.message
  return `Nie udało się zapisać: ${reason}`
}
