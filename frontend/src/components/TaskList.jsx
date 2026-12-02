import { WEEKDAY_NAMES, formatTime, parseLocalDateTime } from '../lib/dates.js'
import { PRIORITIES } from '../lib/labels.js'
import { sortTasks } from '../lib/planItems.js'

function formatDayTime(value) {
  const date = parseLocalDateTime(value)
  const weekday = WEEKDAY_NAMES[(date.getDay() + 6) % 7].short
  const month = String(date.getMonth() + 1).padStart(2, '0')
  return `${weekday} ${date.getDate()}.${month} ${formatTime(date)}`
}

function formatEstimate(minutes) {
  if (!minutes) return null
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  if (hours === 0) return `${rest} min`
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`
}

export default function TaskList({ tasks, onToggle, onTaskClick }) {
  if (tasks.length === 0) {
    return <p className="py-8 text-center text-sm text-muted">Brak zadań.</p>
  }
  return (
    <ul className="divide-y divide-border">
      {sortTasks(tasks).map((task) => {
        const done = task.status === 'done'
        const priority = PRIORITIES[task.priority]
        const estimate = formatEstimate(task.estimated_minutes)
        return (
          <li key={task.id} className="flex items-start gap-3 py-3">
            <input
              type="checkbox"
              checked={done}
              onChange={() => onToggle?.(task)}
              aria-label={`Zrobione: ${task.title}`}
              className="mt-1 size-4 accent-primary"
            />
            <button
              type="button"
              onClick={() => onTaskClick?.(task)}
              className="min-w-0 flex-1 text-left"
            >
              <span className={`block font-medium ${done ? 'text-muted line-through' : ''}`}>
                {task.title}
              </span>
              <span className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
                {task.deadline && <span>termin: {formatDayTime(task.deadline)}</span>}
                {estimate && <span>{estimate}</span>}
                {priority && (
                  <span className={`rounded-full px-2 py-0.5 ${priority.classes}`}>
                    {priority.label}
                  </span>
                )}
                <span>
                  {task.scheduled_start
                    ? `zaplanowane ${formatDayTime(task.scheduled_start)}`
                    : 'do zaplanowania'}
                </span>
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
