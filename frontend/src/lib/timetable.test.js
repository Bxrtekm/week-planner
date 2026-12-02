import { describe, expect, it } from 'vitest'
import { describeException, formatOccurrences, nextWeekLabel } from './timetable.js'

describe('nextWeekLabel', () => {
  it('przełącza A -> B -> off -> A', () => {
    expect(nextWeekLabel('A')).toBe('B')
    expect(nextWeekLabel('B')).toBe('off')
    expect(nextWeekLabel('off')).toBe('A')
  })
})

describe('describeException', () => {
  it('opisuje zamianę dnia', () => {
    expect(describeException({ kind: 'swap', swap_weekday: 4, swap_week_label: 'B' })).toBe(
      'zajęcia jak w piątek, tydzień B',
    )
  })

  it('opisuje dzień wolny', () => {
    expect(describeException({ kind: 'day_off' })).toBe('dzień wolny')
  })
})

describe('formatOccurrences', () => {
  it('formatuje liczbę terminów i datę końca', () => {
    expect(formatOccurrences(58, '2027-01-29')).toBe(
      'W kalendarzu jest 58 terminów zajęć do 29.01.2027',
    )
  })
})
