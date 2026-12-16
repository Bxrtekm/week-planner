import { WEEKDAY_NAMES, formatTime, isSameDay } from '../lib/dates.js'
import { layoutDay } from '../lib/layout.js'
import { EVENT_KINDS, TASK_CLASSES } from '../lib/labels.js'

const START_HOUR = 7
const END_HOUR = 21
const PX_PER_MINUTE = 0.8
const HOURS = Array.from({ length: END_HOUR - START_HOUR }, (_, i) => START_HOUR + i)
const GRID_HEIGHT = (END_HOUR - START_HOUR) * 60 * PX_PER_MINUTE

function itemClasses(item) {
  if (item.type === 'task') {
    return `${TASK_CLASSES} ${item.done ? 'line-through opacity-60' : ''}`
  }
  return (EVENT_KINDS[item.kind] ?? EVENT_KINDS.other).classes
}

function GridItem({ entry, onItemClick }) {
  const { item, top, height, column, columns, clippedStart, clippedEnd } = entry
  const width = 100 / columns
  return (
    <button
      type="button"
      onClick={() => onItemClick?.(item)}
      title={`${item.title} (${formatTime(item.start)}–${formatTime(item.end)})`}
      className={`absolute overflow-hidden border px-1.5 py-0.5 text-left text-xs leading-tight hover:brightness-95 ${itemClasses(item)} ${clippedStart ? 'rounded-t-none' : 'rounded-t-md'} ${clippedEnd ? 'rounded-b-none' : 'rounded-b-md'}`}
      style={{
        top: top * PX_PER_MINUTE,
        height: Math.max(height * PX_PER_MINUTE, 18) - 1,
        left: `calc(${column * width}% + 1px)`,
        width: `calc(${width}% - 2px)`,
      }}
    >
      <span className="font-medium">{item.title}</span>
      <span className="block opacity-80">{formatTime(item.start)}</span>
    </button>
  )
}

export default function TimeGrid({ days, items, today, onItemClick }) {
  return (
    <div className="max-h-[32rem] overflow-auto rounded-lg border border-border">
      <div className="flex" style={{ minWidth: days.length > 1 ? 560 : 0 }}>
        <div className="w-12 shrink-0 border-r border-border">
          <div className="sticky top-0 z-10 h-9 border-b border-border bg-surface" />
          <div className="relative" style={{ height: GRID_HEIGHT }}>
            {HOURS.slice(1).map((hour) => (
              <span
                key={hour}
                className="absolute right-1 -translate-y-1/2 text-[10px] text-muted"
                style={{ top: (hour - START_HOUR) * 60 * PX_PER_MINUTE }}
              >
                {hour}:00
              </span>
            ))}
          </div>
        </div>
        {days.map((day) => {
          const isToday = isSameDay(day, today)
          const weekday = WEEKDAY_NAMES[(day.getDay() + 6) % 7].short
          const entries = layoutDay(items, day, { startHour: START_HOUR, endHour: END_HOUR })
          return (
            <div
              key={day.getTime()}
              className={`min-w-0 flex-1 border-r border-border last:border-r-0 ${isToday ? 'bg-secondary/60' : ''}`}
            >
              <div
                className={`sticky top-0 z-10 flex h-9 items-center justify-center border-b border-border text-xs ${isToday ? 'bg-secondary font-semibold text-accent' : 'bg-surface text-muted'}`}
              >
                {weekday} {day.getDate()}
              </div>
              <div className="relative" style={{ height: GRID_HEIGHT }}>
                {HOURS.map((hour) => (
                  <div
                    key={hour}
                    className="absolute inset-x-0 border-t border-border/70"
                    style={{ top: (hour - START_HOUR) * 60 * PX_PER_MINUTE }}
                  />
                ))}
                {entries.map((entry) => (
                  <GridItem
                    key={`${entry.item.type}-${entry.item.id}`}
                    entry={entry}
                    onItemClick={onItemClick}
                  />
                ))}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
