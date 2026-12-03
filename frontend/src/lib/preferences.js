// Formularz preferencji planowania: godziny `HH:MM`, przerwa jako tekst z pola.
const TIME_FIELDS = ['weekday_start', 'weekday_end', 'weekend_start', 'weekend_end']
const HOURS_ORDER = 'Godziny nauki: początek musi być przed końcem.'
const BREAK_RANGE = 'Przerwa musi mieć od 0 do 120 minut.'

const isTime = (value) => /^\d{2}:\d{2}$/.test(value ?? '')

export function validatePreferences(form) {
  const pairs = [
    [form.weekday_start, form.weekday_end],
    [form.weekend_start, form.weekend_end],
  ]
  // Godziny `HH:MM` porównują się poprawnie jako tekst.
  if (pairs.some(([start, end]) => !isTime(start) || !isTime(end) || start >= end)) {
    return HOURS_ORDER
  }
  const breakText = String(form.break_minutes ?? '').trim()
  const minutes = Number(breakText)
  if (!/^\d+$/.test(breakText) || minutes > 120) return BREAK_RANGE
  return null
}

export function toPayload(form) {
  const payload = { break_minutes: Number(form.break_minutes) }
  for (const field of TIME_FIELDS) payload[field] = `${form[field]}:00`
  return payload
}

export function fromPreferences(preferences) {
  const form = { break_minutes: String(preferences.break_minutes) }
  for (const field of TIME_FIELDS) form[field] = preferences[field].slice(0, 5)
  return form
}
