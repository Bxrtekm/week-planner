const SCHEDULE_FIELDS = new Set([
  'start',
  'end',
  'scheduled_start',
  'scheduled_end',
  'deadline',
])

// Tytuł karty propozycji. `options.isClassOccurrence` (albo `series_id` w payloadzie)
// oznacza usunięcie terminu zajęć, które jest jego odwołaniem.
export function proposalTitle(kind, payload = {}, options = {}) {
  switch (kind) {
    case 'create_task':
      return '➕ Nowe zadanie'
    case 'create_event':
      return '➕ Nowe wydarzenie'
    case 'update_task':
    case 'update_event': {
      const fields = Object.keys(payload ?? {})
      const onlySchedule = fields.length > 0 && fields.every((f) => SCHEDULE_FIELDS.has(f))
      return onlySchedule ? '↔ Przesuń' : '✎ Zmień'
    }
    case 'delete_event':
      return options.isClassOccurrence || payload?.series_id != null
        ? '🚫 Odwołaj termin'
        : '🗑 Usuń'
    case 'delete_task':
      return '🗑 Usuń'
    default:
      return 'Propozycja'
  }
}

export function statusLabel(status, error) {
  if (status === 'applied') return '✓ Zatwierdzono'
  if (status === 'rejected') return '✗ Odrzucono'
  if (status === 'failed') return `⚠ Nie udało się: ${error ?? 'nieznany błąd'}`
  return ''
}
