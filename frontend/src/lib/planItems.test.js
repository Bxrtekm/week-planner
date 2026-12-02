import { describe, expect, it } from 'vitest'
import { sortTasks, toPlanItems, weekStats } from './planItems.js'

const task = (over) => ({
  id: 1, title: 't', description: null, deadline: null, priority: 'medium',
  estimated_minutes: null, status: 'todo', scheduled_start: null, scheduled_end: null,
  ...over,
})
const event = (over) => ({
  id: 1, title: 'e', description: null, location: null,
  start: '2026-11-18T10:00:00', end: '2026-11-18T11:00:00', kind: 'class',
  series_id: null, occurrence_date: null, is_detached: false, ...over,
})

describe('weekStats', () => {
  it('returns zeros for empty data', () => {
    expect(weekStats([], [], new Date(2026, 10, 18))).toEqual({
      classesThisWeek: 0, todoCount: 0, nextDeadline: null,
    })
  })
  it('counts only classes from the current week', () => {
    const events = [
      event({ id: 1, start: '2026-11-16T08:00:00', end: '2026-11-16T09:00:00' }),
      event({ id: 2, start: '2026-11-22T08:00:00', end: '2026-11-22T09:00:00' }),
      event({ id: 3, start: '2026-11-23T08:00:00', end: '2026-11-23T09:00:00' }),
      event({ id: 4, kind: 'exam' }),
    ]
    expect(weekStats(events, [], new Date(2026, 10, 18)).classesThisWeek).toBe(2)
  })
  it('picks the nearest deadline, skipping done and past ones', () => {
    const tasks = [
      task({ id: 1, title: 'przeszłe', deadline: '2026-11-10T12:00:00' }),
      task({ id: 2, title: 'zrobione', deadline: '2026-11-19T12:00:00', status: 'done' }),
      task({ id: 3, title: 'późne', deadline: '2026-11-25T12:00:00' }),
      task({ id: 4, title: 'bliskie', deadline: '2026-11-20T12:00:00' }),
      task({ id: 5, title: 'bez terminu' }),
    ]
    const stats = weekStats([], tasks, new Date(2026, 10, 18, 15))
    expect(stats.todoCount).toBe(4)
    expect(stats.nextDeadline.title).toBe('bliskie')
    expect(stats.nextDeadline.deadline).toEqual(new Date(2026, 10, 20, 12))
  })
})

describe('sortTasks', () => {
  it('orders todo by deadline, undated todo, then done', () => {
    const sorted = sortTasks([
      task({ id: 1, status: 'done', deadline: '2026-11-18T10:00:00' }),
      task({ id: 2 }),
      task({ id: 3, deadline: '2026-11-20T10:00:00' }),
      task({ id: 4, deadline: '2026-11-19T10:00:00' }),
    ])
    expect(sorted.map((t) => t.id)).toEqual([4, 3, 2, 1])
  })
})

describe('toPlanItems', () => {
  it('skips unscheduled tasks and flags done tasks and series events', () => {
    const items = toPlanItems(
      [event({ id: 5, series_id: 2 })],
      [
        task({ id: 1 }),
        task({
          id: 2, status: 'done',
          scheduled_start: '2026-11-18T12:00:00', scheduled_end: '2026-11-18T13:00:00',
        }),
      ],
    )
    expect(items).toHaveLength(2)
    const ev = items.find((i) => i.type === 'event')
    const tk = items.find((i) => i.type === 'task')
    expect(ev.isSeries).toBe(true)
    expect(ev.start).toEqual(new Date(2026, 10, 18, 10))
    expect(tk.done).toBe(true)
    expect(tk.id).toBe(2)
  })
})
