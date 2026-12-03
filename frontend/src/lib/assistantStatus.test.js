import { describe, expect, it } from 'vitest'
import { assistantStatusText } from './assistantStatus.js'

describe('assistantStatusText', () => {
  it('klucz skonfigurowany', () => {
    expect(assistantStatusText({ configured: true, model: 'gemini-3.5-flash-lite' })).toBe(
      'Klucz Gemini skonfigurowany ✓ · model gemini-3.5-flash-lite',
    )
  })

  it('brak klucza', () => {
    expect(assistantStatusText({ configured: false, model: 'gemini-3.5-flash-lite' })).toBe(
      'Brak klucza Gemini — asystent jest wyłączony.',
    )
  })
})
