import { addDays, parseLocalDateTime, startOfWeek } from './dates.js'

export function toPlanItems(events, tasks) {
  const items = events.map((event) => ({
    type: 'event',
    id: event.id,
    title: event.title,
    start: parseLocalDateTime(event.start),
    end: parseLocalDateTime(event.end),
    kind: event.kind,
    done: false,
    isSeries: event.series_id != null,
    source: event,
  }))
  for (const task of tasks) {
    if (!task.scheduled_start || !task.scheduled_end) continue
    items.push({
      type: 'task',
      id: task.id,
      title: task.title,
      start: parseLocalDateTime(task.scheduled_start),
      end: parseLocalDateTime(task.scheduled_end),
      kind: null,
      done: task.status === 'done',
      isSeries: false,
      source: task,
    })
  }
  return items
}

export function weekStats(events, tasks, today) {
  const weekStart = startOfWeek(today)
  const weekEnd = addDays(weekStart, 7)
  const dayStart = new Date(today.getFullYear(), today.getMonth(), today.getDate())

  const classesThisWeek = events.filter((event) => {
    if (event.kind !== 'class') return false
    const start = parseLocalDateTime(event.start)
    return start >= weekStart && start < weekEnd
  }).length

  const todo = tasks.filter((task) => task.status === 'todo')
  let nextDeadline = null
  for (const task of todo) {
    if (!task.deadline) continue
    const deadline = parseLocalDateTime(task.deadline)
    if (deadline < dayStart) continue
    if (!nextDeadline || deadline < nextDeadline.deadline) {
      nextDeadline = { title: task.title, deadline }
    }
  }
  return { classesThisWeek, todoCount: todo.length, nextDeadline }
}

export function sortTasks(tasks) {
  const rank = (task) => {
    if (task.status === 'done') return 2
    return task.deadline ? 0 : 1
  }
  return [...tasks].sort((a, b) => {
    const byRank = rank(a) - rank(b)
    if (byRank !== 0) return byRank
    if (rank(a) === 0) return a.deadline.localeCompare(b.deadline)
    return 0
  })
}
