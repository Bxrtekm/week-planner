import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Button, Card } from './ui.jsx'
import TaskList from './TaskList.jsx'
import TimeGrid from './TimeGrid.jsx'
import { formatDayTitle, formatWeekRange, weekDays } from '../lib/dates.js'

export default function CalendarCard({
  view,
  anchor,
  today,
  items,
  tasks,
  error,
  onViewChange,
  onShift,
  onToday,
  onToggleTask,
  onItemClick,
  onTaskClick,
  onAddEvent,
  onAddTask,
}) {
  const todoCount = tasks.filter((task) => task.status === 'todo').length
  const tabs = [
    ['day', 'Dzień'],
    ['week', 'Tydzień'],
    ['tasks', `Zadania (${todoCount})`],
  ]
  const title = view === 'day' ? formatDayTitle(anchor) : formatWeekRange(anchor)
  const tabClass = (active) =>
    `rounded-lg px-3 py-1.5 text-sm font-medium transition ${active ? 'bg-secondary text-primary' : 'text-muted hover:text-foreground'}`

  return (
    <Card className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">{view === 'tasks' ? 'Zadania' : title}</h2>
        {view !== 'tasks' && (
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              className="px-2"
              aria-label="Poprzedni"
              onClick={() => onShift(-1)}
            >
              <ChevronLeft className="size-4" aria-hidden="true" />
            </Button>
            <Button variant="outline" onClick={onToday}>
              Dziś
            </Button>
            <Button
              variant="ghost"
              className="px-2"
              aria-label="Następny"
              onClick={() => onShift(1)}
            >
              <ChevronRight className="size-4" aria-hidden="true" />
            </Button>
          </div>
        )}
      </div>

      <div className="flex gap-1" role="tablist">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={view === id}
            className={tabClass(view === id)}
            onClick={() => onViewChange(id)}
          >
            {label}
          </button>
        ))}
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}

      {view === 'tasks' ? (
        <TaskList tasks={tasks} onToggle={onToggleTask} onTaskClick={onTaskClick} />
      ) : (
        <TimeGrid
          days={view === 'day' ? [anchor] : weekDays(anchor)}
          items={items}
          today={today}
          onItemClick={onItemClick}
        />
      )}

      <div className="flex gap-2 border-t border-border pt-3">
        <Button variant="outline" onClick={onAddEvent}>
          + Dodaj wydarzenie
        </Button>
        <Button variant="outline" onClick={onAddTask}>
          + Dodaj zadanie
        </Button>
      </div>
    </Card>
  )
}
