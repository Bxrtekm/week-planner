// Daty lokalne: backend używa czasu lokalnego bez strefy, więc nigdy
// nie korzystamy z toISOString() ani z new Date("YYYY-MM-DD") (to jest UTC).

const pad = (n) => String(n).padStart(2, '0')

export const WEEKDAY_NAMES = [
  { full: 'Poniedziałek', short: 'pon' },
  { full: 'Wtorek', short: 'wt' },
  { full: 'Środa', short: 'śr' },
  { full: 'Czwartek', short: 'czw' },
  { full: 'Piątek', short: 'pt' },
  { full: 'Sobota', short: 'sob' },
  { full: 'Niedziela', short: 'nd' },
]

const MONTHS_GENITIVE = [
  'stycznia', 'lutego', 'marca', 'kwietnia', 'maja', 'czerwca',
  'lipca', 'sierpnia', 'września', 'października', 'listopada', 'grudnia',
]

export function parseLocalDate(value) {
  const [year, month, day] = value.slice(0, 10).split('-').map(Number)
  return new Date(year, month - 1, day)
}

export function parseLocalDateTime(value) {
  const [datePart, timePart = '00:00'] = value.split('T')
  const [year, month, day] = datePart.split('-').map(Number)
  const [hours, minutes, seconds = 0] = timePart.split(':').map(Number)
  return new Date(year, month - 1, day, hours, minutes, Math.floor(seconds))
}

export function toLocalDateString(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function toLocalDateTimeString(date) {
  return `${toLocalDateString(date)}T${pad(date.getHours())}:${pad(date.getMinutes())}:00`
}

export function addDays(date, days) {
  const result = new Date(date)
  result.setDate(result.getDate() + days)
  return result
}

export function startOfWeek(date) {
  const offset = (date.getDay() + 6) % 7
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() - offset)
}

export function weekDays(date) {
  const monday = startOfWeek(date)
  return Array.from({ length: 7 }, (_, index) => addDays(monday, index))
}

export function isSameDay(a, b) {
  return toLocalDateString(a) === toLocalDateString(b)
}

export function formatTime(date) {
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function formatWeekRange(date) {
  const days = weekDays(date)
  const first = days[0]
  const last = days[6]
  const firstMonth = MONTHS_GENITIVE[first.getMonth()]
  const lastMonth = MONTHS_GENITIVE[last.getMonth()]
  if (first.getFullYear() !== last.getFullYear()) {
    return `${first.getDate()} ${firstMonth} ${first.getFullYear()} – ${last.getDate()} ${lastMonth} ${last.getFullYear()}`
  }
  if (first.getMonth() !== last.getMonth()) {
    return `${first.getDate()} ${firstMonth} – ${last.getDate()} ${lastMonth} ${last.getFullYear()}`
  }
  return `${first.getDate()} – ${last.getDate()} ${lastMonth} ${last.getFullYear()}`
}

export function formatDayTitle(date) {
  const weekday = WEEKDAY_NAMES[(date.getDay() + 6) % 7].full
  return `${weekday}, ${date.getDate()} ${MONTHS_GENITIVE[date.getMonth()]} ${date.getFullYear()}`
}
