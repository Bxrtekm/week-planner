import { describe, expect, it } from 'vitest'
import { layoutDay } from './layout.js'

const day = new Date(2026, 10, 18)
const item = (sh, sm, eh, em, over = {}) => ({
  id: 1,
  start: new Date(2026, 10, 18, sh, sm),
  end: new Date(2026, 10, 18, eh, em),
  ...over,
})

describe('layoutDay', () => {
  it('splits overlapping items into columns', () => {
    const r = layoutDay([item(10, 0, 11, 0, { id: 1 }), item(10, 30, 12, 0, { id: 2 })], day)
    expect(r.map((x) => [x.column, x.columns])).toEqual([[0, 2], [1, 2]])
  })
  it('keeps adjacent items in a single column', () => {
    const r = layoutDay([item(8, 0, 9, 0, { id: 1 }), item(9, 0, 10, 0, { id: 2 })], day)
    expect(r.map((x) => x.columns)).toEqual([1, 1])
  })
  it('clips the start to the window', () => {
    const [r] = layoutDay([item(6, 0, 8, 0)], day)
    expect([r.top, r.height, r.clippedStart]).toEqual([0, 60, true])
  })
  it('clips the end to the window', () => {
    const [r] = layoutDay([item(20, 0, 22, 30)], day)
    expect([r.top, r.height, r.clippedEnd]).toEqual([780, 60, true])
  })
  it('omits items outside the window or on another day', () => {
    const previous = {
      id: 9, start: new Date(2026, 10, 17, 22), end: new Date(2026, 10, 18, 1),
    }
    expect(layoutDay([previous, item(5, 0, 6, 30)], day)).toEqual([])
  })
})
