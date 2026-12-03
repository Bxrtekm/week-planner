import { describe, expect, it } from 'vitest'
import { hasMissedTasks, planRows, unplacedText } from './schedulePlan.js'
import { proposalTitle } from './proposals.js'

const DAY_PLAN = {
  mode: 'day',
  date: '2026-12-09',
  items: [
    {
      task_id: 4,
      title: 'Sprawozdanie z fizyki',
      start: '2026-12-09T10:00:00',
      end: '2026-12-09T11:30:00',
      after_deadline: false,
    },
    {
      task_id: 5,
      title: 'Algebra – powtórka',
      start: '2026-12-09T13:15:00',
      end: '2026-12-09T14:00:00',
      after_deadline: true,
    },
  ],
  unplaced: [],
}

const CATCH_UP = {
  mode: 'catch_up',
  items: [
    {
      task_id: 4,
      title: 'Sprawozdanie z fizyki',
      start: '2026-12-10T10:00:00',
      end: '2026-12-10T11:30:00',
      after_deadline: false,
    },
  ],
  unplaced: [],
}

describe('planRows', () => {
  it('plan dnia: same godziny', () => {
    expect(planRows(DAY_PLAN)).toEqual([
      { time: '10:00–11:30', title: 'Sprawozdanie z fizyki', afterDeadline: false },
      { time: '13:15–14:00', title: 'Algebra – powtórka', afterDeadline: true },
    ])
  })

  it('przeplanowanie: dzień i godziny', () => {
    expect(planRows(CATCH_UP)).toEqual([
      {
        time: 'czw 10.12, 10:00–11:30',
        title: 'Sprawozdanie z fizyki',
        afterDeadline: false,
      },
    ])
  })
})

describe('unplacedText', () => {
  it('brak pozycji', () => {
    expect(unplacedText(DAY_PLAN)).toBeNull()
    expect(unplacedText({ ...DAY_PLAN, unplaced: undefined })).toBeNull()
  })

  it('jedna i dwie pozycje', () => {
    const one = {
      ...DAY_PLAN,
      unplaced: [
        { task_id: 7, title: 'Projekt z baz danych', reason: 'nie mieści się dziś (180 min)' },
      ],
    }
    expect(unplacedText(one)).toBe(
      'Nie mieści się dziś: Projekt z baz danych (180 min) — podziel je na mniejsze zadania',
    )
    const two = {
      ...CATCH_UP,
      unplaced: [
        {
          task_id: 7,
          title: 'Projekt',
          reason: 'nie mieści się w najbliższych 7 dniach (900 min)',
        },
        {
          task_id: 8,
          title: 'Esej',
          reason: 'nie mieści się w najbliższych 7 dniach (800 min)',
        },
      ],
    }
    expect(unplacedText(two)).toBe(
      'Nie mieści się w najbliższych 7 dniach: Projekt (900 min), Esej (800 min) — ' +
        'podziel je na mniejsze zadania',
    )
  })
})

describe('proposalTitle dla planu', () => {
  it('plan dnia i przeplanowanie', () => {
    expect(proposalTitle('schedule_plan', DAY_PLAN)).toBe('🗓 Plan dnia · śr 9.12')
    expect(proposalTitle('schedule_plan', CATCH_UP)).toBe('🔁 Przeplanowanie')
  })
})

describe('hasMissedTasks', () => {
  const now = new Date(2026, 11, 9, 12, 0)
  it('zadanie do zrobienia z minionym blokiem', () => {
    const tasks = [
      { status: 'todo', scheduled_end: '2026-12-09T11:00:00' },
      { status: 'done', scheduled_end: '2026-12-08T11:00:00' },
    ]
    expect(hasMissedTasks(tasks, now)).toBe(true)
  })

  it('brak zaległości', () => {
    const tasks = [
      { status: 'todo', scheduled_end: '2026-12-09T13:00:00' },
      { status: 'todo', scheduled_end: null },
      { status: 'done', scheduled_end: '2026-12-08T11:00:00' },
    ]
    expect(hasMissedTasks(tasks, now)).toBe(false)
  })
})
