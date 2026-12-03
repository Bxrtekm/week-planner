import { describe, expect, it } from 'vitest'
import { fromPreferences, toPayload, validatePreferences } from './preferences.js'

const FORM = {
  weekday_start: '08:00',
  weekday_end: '20:00',
  weekend_start: '10:00',
  weekend_end: '18:00',
  break_minutes: '15',
}

describe('validatePreferences', () => {
  it('przyjmuje poprawne wartości', () => {
    expect(validatePreferences(FORM)).toBeNull()
    expect(validatePreferences({ ...FORM, break_minutes: '0' })).toBeNull()
    expect(validatePreferences({ ...FORM, break_minutes: '120' })).toBeNull()
  })

  it('wymaga początku przed końcem w obu parach', () => {
    const message = 'Godziny nauki: początek musi być przed końcem.'
    expect(validatePreferences({ ...FORM, weekday_end: '08:00' })).toBe(message)
    expect(validatePreferences({ ...FORM, weekend_start: '19:00' })).toBe(message)
    expect(validatePreferences({ ...FORM, weekday_start: '' })).toBe(message)
  })

  it('wymaga przerwy od 0 do 120 minut', () => {
    const message = 'Przerwa musi mieć od 0 do 120 minut.'
    for (const value of ['-1', '121', '', '7.5', 'abc']) {
      expect(validatePreferences({ ...FORM, break_minutes: value })).toBe(message)
    }
  })
})

describe('toPayload / fromPreferences', () => {
  it('zamienia godziny na HH:MM:SS i przerwę na liczbę', () => {
    expect(toPayload(FORM)).toEqual({
      weekday_start: '08:00:00',
      weekday_end: '20:00:00',
      weekend_start: '10:00:00',
      weekend_end: '18:00:00',
      break_minutes: 15,
    })
  })

  it('odwraca format z API', () => {
    expect(fromPreferences(toPayload(FORM))).toEqual(FORM)
  })
})
