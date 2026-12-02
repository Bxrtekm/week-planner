export const EVENT_KINDS = {
  class: { label: 'Zajęcia', classes: 'border-blue-300 bg-blue-100 text-blue-900', dot: 'bg-blue-500' },
  exam: { label: 'Egzamin', classes: 'border-red-300 bg-red-100 text-red-900', dot: 'bg-red-500' },
  meeting: { label: 'Spotkanie', classes: 'border-teal-300 bg-teal-100 text-teal-900', dot: 'bg-teal-500' },
  work: { label: 'Praca', classes: 'border-indigo-300 bg-indigo-100 text-indigo-900', dot: 'bg-indigo-500' },
  other: { label: 'Inne', classes: 'border-gray-300 bg-gray-100 text-gray-800', dot: 'bg-gray-500' },
}

export const TASK_CLASSES = 'border-dashed border-emerald-500 bg-emerald-50 text-emerald-900'

export const PRIORITIES = {
  low: { label: 'niski', classes: 'bg-gray-100 text-gray-700' },
  medium: { label: 'średni', classes: 'bg-amber-100 text-amber-800' },
  high: { label: 'wysoki', classes: 'bg-red-100 text-red-800' },
}

export const CLASS_FORMS = {
  lecture: 'wykład',
  exercise: 'ćwiczenia',
  lab: 'laboratorium',
  seminar: 'seminarium',
  project: 'projekt',
}

export const WEEK_LABELS = { A: 'tydzień A', B: 'tydzień B', off: 'wolny' }
