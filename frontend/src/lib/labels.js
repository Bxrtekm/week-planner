export const EVENT_KINDS = {
  class: { label: 'Zajęcia', classes: 'border-blue-300 bg-blue-100 text-blue-900 dark:border-blue-700 dark:bg-blue-950 dark:text-blue-100', dot: 'bg-blue-500' },
  exam: { label: 'Egzamin', classes: 'border-red-300 bg-red-100 text-red-900 dark:border-red-700 dark:bg-red-950 dark:text-red-100', dot: 'bg-red-500' },
  meeting: { label: 'Spotkanie', classes: 'border-teal-300 bg-teal-100 text-teal-900 dark:border-teal-700 dark:bg-teal-950 dark:text-teal-100', dot: 'bg-teal-500' },
  work: { label: 'Praca', classes: 'border-indigo-300 bg-indigo-100 text-indigo-900 dark:border-indigo-700 dark:bg-indigo-950 dark:text-indigo-100', dot: 'bg-indigo-500' },
  other: { label: 'Inne', classes: 'border-gray-300 bg-gray-100 text-gray-800 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-100', dot: 'bg-gray-500' },
}

export const TASK_CLASSES = 'border-dashed border-emerald-500 bg-emerald-50 text-emerald-900 dark:border-emerald-500 dark:bg-emerald-950 dark:text-emerald-100'

// Wygaszone kolorem, nie przezroczystością, żeby tekst był czytelny.
export const DONE_TASK_CLASSES = 'border-dashed border-border bg-surface text-muted line-through'

export const PRIORITIES = {
  low: { label: 'niski', classes: 'bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-100' },
  medium: { label: 'średni', classes: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-100' },
  high: { label: 'wysoki', classes: 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-100' },
}

export const CLASS_FORMS = {
  lecture: 'wykład',
  exercises: 'ćwiczenia',
  lab: 'laboratorium',
  seminar: 'seminarium',
  other: 'inne',
}

export const CLASS_WEEKS = { A: 'A', B: 'B', AB: 'A i B' }

export const EXCEPTION_KINDS = { day_off: 'dzień wolny', swap: 'zamiana' }

// Krótkie nazwy na kafelkach tygodni
export const WEEK_TILE_LABELS = { A: 'A', B: 'B', off: 'wolny' }

export const WEEK_TILE_CLASSES = {
  A: 'border-blue-300 bg-blue-100 text-blue-900 dark:border-blue-700 dark:bg-blue-950 dark:text-blue-100',
  B: 'border-teal-300 bg-teal-100 text-teal-900 dark:border-teal-700 dark:bg-teal-950 dark:text-teal-100',
  off: 'border-gray-300 bg-gray-100 text-gray-600 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-300',
}

export const WEEK_LABELS = { A: 'tydzień A', B: 'tydzień B', off: 'wolny' }
