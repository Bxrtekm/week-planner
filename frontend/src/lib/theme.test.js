import { describe, expect, it, vi } from 'vitest'
import { createTheme, loadTheme, resolveTheme } from './theme.js'

function setup(systemDark = false) {
  let listener
  const root = { dataset: {} }
  const media = {
    matches: systemDark,
    addEventListener: (_type, callback) => {
      listener = callback
    },
  }
  const setSystem = (dark) => {
    media.matches = dark
    listener({ matches: dark })
  }
  return { root, setSystem, theme: createTheme({ root, media }) }
}

describe('resolveTheme', () => {
  it('jawny wybór wygrywa z systemem, reszta bierze motyw systemu', () => {
    expect(resolveTheme('light', true)).toBe('light')
    expect(resolveTheme('dark', false)).toBe('dark')
    expect(resolveTheme('system', true)).toBe('dark')
    expect(resolveTheme('system', false)).toBe('light')
    expect(resolveTheme(undefined, true)).toBe('dark')
  })
})

describe('createTheme', () => {
  it('„systemowy” śledzi zmianę motywu systemu', () => {
    const { root, setSystem, theme } = setup(false)
    theme.apply('system')
    expect(root.dataset.theme).toBe('light')
    setSystem(true)
    expect(root.dataset.theme).toBe('dark')
  })

  it('jawny wybór ignoruje zmianę motywu systemu', () => {
    const { root, setSystem, theme } = setup(true)
    theme.apply('light')
    setSystem(false)
    setSystem(true)
    expect(root.dataset.theme).toBe('light')
    expect(theme.current()).toBe('light')
  })

  it('nieznana wartość oznacza motyw systemu', () => {
    const { root, theme } = setup(true)
    theme.apply('blue')
    expect(theme.current()).toBe('system')
    expect(root.dataset.theme).toBe('dark')
  })
})

describe('loadTheme', () => {
  it('stosuje zapisany motyw', async () => {
    const apply = vi.fn()
    await loadTheme(async () => ({ theme: 'dark' }), apply)
    expect(apply.mock.calls).toEqual([['system'], ['dark']])
  })

  it('błąd odczytu zostawia motyw systemu i nie rzuca', async () => {
    const apply = vi.fn()
    await loadTheme(() => Promise.reject(new Error('brak')), apply)
    expect(apply.mock.calls).toEqual([['system']])
  })

  it('nie czeka bez końca na backend', async () => {
    const apply = vi.fn()
    await loadTheme(() => new Promise(() => {}), apply, 10)
    expect(apply.mock.calls).toEqual([['system']])
  })

  it('spóźniona odpowiedź nie nadpisuje wyboru użytkownika', async () => {
    const apply = vi.fn()
    let answer
    const late = new Promise((resolve) => {
      answer = resolve
    })
    await loadTheme(() => late, apply, 10)
    apply('light')
    answer({ theme: 'dark' })
    await late
    await Promise.resolve()
    expect(apply.mock.calls).toEqual([['system'], ['light']])
  })
})
