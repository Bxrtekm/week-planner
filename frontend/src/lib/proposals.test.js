import { describe, expect, it } from 'vitest'
import { isDeleteProposal, proposalTitle, statusLabel } from './proposals.js'

describe('proposalTitle', () => {
  it('tworzenie', () => {
    expect(proposalTitle('create_task', {})).toBe('➕ Nowe zadanie')
    expect(proposalTitle('create_event', {})).toBe('➕ Nowe wydarzenie')
  })

  it('przesunięcie, gdy zmieniają się tylko daty i godziny', () => {
    expect(proposalTitle('update_task', { scheduled_start: 'a', scheduled_end: 'b' })).toBe(
      '↔ Przesuń',
    )
    expect(proposalTitle('update_event', { start: 'a', end: 'b' })).toBe('↔ Przesuń')
    expect(proposalTitle('update_task', { deadline: 'a' })).toBe('↔ Przesuń')
  })

  it('zmiana, gdy zmienia się coś jeszcze', () => {
    expect(proposalTitle('update_task', { title: 'Nowy' })).toBe('✎ Zmień')
    expect(proposalTitle('update_event', { start: 'a', location: 's. 5' })).toBe('✎ Zmień')
    expect(proposalTitle('update_task', {})).toBe('✎ Zmień')
  })

  it('pomija klucze techniczne z `_`', () => {
    expect(
      proposalTitle('update_task', { scheduled_start: 'a', _target: { title: 'X' } }),
    ).toBe('↔ Przesuń')
  })

  it('usuwanie', () => {
    expect(proposalTitle('delete_task', {})).toBe('🗑 Usuń')
    expect(proposalTitle('delete_event', {})).toBe('🗑 Usuń')
  })

  it('odwołanie terminu zajęć', () => {
    expect(proposalTitle('delete_event', {}, { isClassOccurrence: true })).toBe(
      '🚫 Odwołaj termin',
    )
    expect(proposalTitle('delete_event', { series_id: 4 })).toBe('🚫 Odwołaj termin')
    expect(proposalTitle('delete_task', {}, { isClassOccurrence: true })).toBe('🗑 Usuń')
  })
})

describe('isDeleteProposal', () => {
  it('usuwanie i odwołanie terminu to karty usuwania', () => {
    expect(isDeleteProposal('delete_task')).toBe(true)
    expect(isDeleteProposal('delete_event')).toBe(true)
    for (const kind of ['create_task', 'update_event', 'import_timetable']) {
      expect(isDeleteProposal(kind)).toBe(false)
    }
  })
})

describe('statusLabel', () => {
  it('etykiety statusów', () => {
    expect(statusLabel('applied')).toBe('✓ Zatwierdzono')
    expect(statusLabel('rejected')).toBe('✗ Odrzucono')
    expect(statusLabel('failed', 'Zadanie nie istnieje')).toBe(
      '⚠ Nie udało się: Zadanie nie istnieje',
    )
    expect(statusLabel('pending')).toBe('')
  })
})
