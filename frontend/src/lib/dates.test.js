import { describe, expect, it } from 'vitest'
import { addDays, formatDayTitle, formatWeekRange, parseLocalDate, startOfWeek,
  toLocalDateString, toLocalDateTimeString, weekDays } from './dates.js'

describe('dates', () => {
  it('serializes local time without UTC shift', () => {
    expect(toLocalDateTimeString(new Date(2026, 10, 18, 23, 30))).toBe('2026-11-18T23:30:00')
  })
  it('parses a date as local midnight', () => {
    const d = parseLocalDate('2026-11-18')
    expect([d.getFullYear(), d.getMonth(), d.getDate(), d.getHours()]).toEqual([2026, 10, 18, 0])
  })
  it('adds calendar days across the DST change', () => {
    expect(toLocalDateString(addDays(new Date(2026, 9, 24), 1))).toBe('2026-10-25')
    expect(toLocalDateString(addDays(new Date(2026, 9, 24), 2))).toBe('2026-10-26')
  })
  it('starts the week on Monday', () => {
    expect(toLocalDateString(startOfWeek(new Date(2026, 10, 18, 12)))).toBe('2026-11-16')
    expect(toLocalDateString(startOfWeek(new Date(2026, 10, 22)))).toBe('2026-11-16')
  })
  it('lists seven consecutive days in the DST week', () => {
    expect(weekDays(new Date(2026, 9, 21)).map(toLocalDateString)).toEqual([
      '2026-10-19', '2026-10-20', '2026-10-21', '2026-10-22', '2026-10-23', '2026-10-24', '2026-10-25'])
  })
  it('formats week ranges in Polish', () => {
    expect(formatWeekRange(new Date(2026, 10, 18))).toBe('16 – 22 listopada 2026')
    expect(formatWeekRange(new Date(2026, 11, 2))).toBe('30 listopada – 6 grudnia 2026')
    expect(formatWeekRange(new Date(2026, 11, 30))).toBe('28 grudnia 2026 – 3 stycznia 2027')
  })
  it('formats a day title in Polish', () => {
    expect(formatDayTitle(new Date(2026, 10, 18))).toBe('Środa, 18 listopada 2026')
  })
})
