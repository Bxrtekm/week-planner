import { describe, expect, it } from 'vitest'
import { PINNED_MINUTES, layoutDay } from './layout.js'

const day = new Date(2026, 10, 18)
const item = (sh, sm, eh, em, over = {}) => ({
  id: 1,
  start: new Date(2026, 10, 18, sh, sm),
  end: new Date(2026, 10, 18, eh, em),
  ...over,
})
// Okno 7:00–21:00 ma 840 minut.
const WINDOW_MINUTES = 840
const placement = (r) => [r.top, r.height, r.clippedStart, r.clippedEnd]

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
  it('pins an item after the window to the bottom edge', () => {
    const r = layoutDay([item(21, 30, 22, 30)], day)
    expect(r).toHaveLength(1)
    expect(placement(r[0])).toEqual([
      WINDOW_MINUTES - PINNED_MINUTES, PINNED_MINUTES, false, true,
    ])
  })
  it('pins an item before the window to the top edge', () => {
    const r = layoutDay([item(5, 0, 6, 0)], day)
    expect(r).toHaveLength(1)
    expect(placement(r[0])).toEqual([0, PINNED_MINUTES, true, false])
  })
  it('pins items touching the window edges from outside', () => {
    const r = layoutDay([item(6, 0, 7, 0, { id: 1 }), item(21, 0, 22, 0, { id: 2 })], day)
    expect(r.map((x) => [x.item.id, ...placement(x)])).toEqual([
      [1, 0, PINNED_MINUTES, true, false],
      [2, WINDOW_MINUTES - PINNED_MINUTES, PINNED_MINUTES, false, true],
    ])
  })
  it('keeps a pinned item beside an item at the window start', () => {
    const r = layoutDay([item(5, 0, 6, 0, { id: 1 }), item(7, 0, 8, 0, { id: 2 })], day)
    expect(r.map((x) => x.columns)).toEqual([2, 2])
    expect(new Set(r.map((x) => x.column))).toEqual(new Set([0, 1]))
  })
  it('omits items from another day', () => {
    // wydarzenie z poprzedniego dnia 22:00–01:00 → pominięte (przypięte jest u siebie)
    const previous = {
      id: 9, start: new Date(2026, 10, 17, 22), end: new Date(2026, 10, 18, 1),
    }
    const nextNight = {
      id: 10, start: new Date(2026, 10, 19, 1), end: new Date(2026, 10, 19, 2),
    }
    const nextDay = {
      id: 11, start: new Date(2026, 10, 19, 10), end: new Date(2026, 10, 19, 11),
    }
    expect(layoutDay([previous, nextNight, nextDay], day)).toEqual([])
    const [own] = layoutDay([previous], new Date(2026, 10, 17))
    expect(placement(own)).toEqual([
      WINDOW_MINUTES - PINNED_MINUTES, PINNED_MINUTES, false, true,
    ])
  })
})
