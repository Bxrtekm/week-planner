import { describe, expect, it } from 'vitest'
import {
  eventFormToPayload,
  taskFormToPayload,
  validateEventForm,
  validateTaskForm,
} from './forms.js'

const eventForm = (over) => ({
  title: 'Egzamin',
  kind: 'exam',
  start: '2026-11-18T10:00',
  end: '2026-11-18T11:30',
  location: '',
  description: '',
  ...over,
})
const taskForm = (over) => ({
  title: 'Raport',
  description: '',
  deadline: '',
  priority: 'medium',
  estimated_minutes: '',
  status: 'todo',
  scheduled_start: '',
  scheduled_end: '',
  ...over,
})

describe('validateEventForm', () => {
  it('akceptuje poprawny formularz', () => {
    expect(validateEventForm(eventForm())).toEqual([])
  })
  it('wymaga tytułu', () => {
    expect(validateEventForm(eventForm({ title: '   ' }))).toEqual([
      'Tytuł jest wymagany',
    ])
  })
  it('wymaga końca po początku', () => {
    const errors = validateEventForm(eventForm({ end: '2026-11-18T10:00' }))
    expect(errors).toContain('Koniec musi być po początku')
    const before = validateEventForm(eventForm({ end: '2026-11-18T09:00' }))
    expect(before).toContain('Koniec musi być po początku')
  })
})

describe('eventFormToPayload', () => {
  it('buduje daty lokalne bez Z', () => {
    const payload = eventFormToPayload(eventForm({ title: ' Egzamin ', location: ' sala 3 ' }))
    expect(payload.start).toBe('2026-11-18T10:00:00')
    expect(payload.end).toBe('2026-11-18T11:30:00')
    expect(payload.title).toBe('Egzamin')
    expect(payload.location).toBe('sala 3')
    expect(payload.description).toBeNull()
    expect(payload.kind).toBe('exam')
  })
})

describe('validateTaskForm', () => {
  it('wymaga tytułu', () => {
    expect(validateTaskForm(taskForm({ title: '' }))).toEqual(['Tytuł jest wymagany'])
  })
  it('odrzuca zerowy szacowany czas', () => {
    expect(validateTaskForm(taskForm({ estimated_minutes: 0 }))).toContain(
      'Szacowany czas musi być większy od zera',
    )
    expect(validateTaskForm(taskForm({ estimated_minutes: '0' }))).toContain(
      'Szacowany czas musi być większy od zera',
    )
  })
  it('pusty szacowany czas jest poprawny', () => {
    expect(validateTaskForm(taskForm())).toEqual([])
  })
  it('wymaga końca po początku zaplanowania', () => {
    const errors = validateTaskForm(
      taskForm({ scheduled_start: '2026-11-18T14:00', scheduled_end: '2026-11-18T13:00' }),
    )
    expect(errors).toContain('Koniec musi być po początku')
  })
})

describe('taskFormToPayload', () => {
  it('liczy koniec jako początek + szacowany czas', () => {
    const payload = taskFormToPayload(
      taskForm({ scheduled_start: '2026-11-18T14:00', estimated_minutes: '90' }),
    )
    expect(payload.scheduled_start).toBe('2026-11-18T14:00:00')
    expect(payload.scheduled_end).toBe('2026-11-18T15:30:00')
    expect(payload.estimated_minutes).toBe(90)
  })
  it('zachowuje wpisany koniec', () => {
    const payload = taskFormToPayload(
      taskForm({
        scheduled_start: '2026-11-18T14:00',
        scheduled_end: '2026-11-18T16:00',
        estimated_minutes: 90,
      }),
    )
    expect(payload.scheduled_end).toBe('2026-11-18T16:00:00')
  })
  it('bez zaplanowania oba pola są null', () => {
    const payload = taskFormToPayload(taskForm())
    expect(payload.scheduled_start).toBeNull()
    expect(payload.scheduled_end).toBeNull()
    expect(payload.estimated_minutes).toBeNull()
    expect(payload.deadline).toBeNull()
  })
})
