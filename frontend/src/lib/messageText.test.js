import { describe, expect, it } from 'vitest'
import { boldParts } from './messageText.js'

describe('boldParts', () => {
  it('wydziela pogrubienia z odpowiedzi modelu', () => {
    expect(boldParts('Jutro: **Projekt** o 18:00, **Fizyka**')).toEqual([
      { text: 'Jutro: ', bold: false },
      { text: 'Projekt', bold: true },
      { text: ' o 18:00, ', bold: false },
      { text: 'Fizyka', bold: true },
    ])
  })

  it('zostawia tekst bez pary gwiazdek, np. w trakcie odpowiedzi', () => {
    expect(boldParts('Jutro: **Proj')).toEqual([{ text: 'Jutro: **Proj', bold: false }])
    expect(boldParts('2 ** 3')).toEqual([{ text: '2 ** 3', bold: false }])
  })

  it('nie zjada gwiazdek potęgowania', () => {
    for (const text of ['x**2 + y**2', '2**3**2', 'ą**2 i b**2']) {
      expect(boldParts(text)).toEqual([{ text, bold: false }])
    }
  })

  it('pusty tekst nie ma części', () => {
    expect(boldParts('')).toEqual([])
  })
})
