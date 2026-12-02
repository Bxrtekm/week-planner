import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import CalendarCard from '../components/CalendarCard.jsx'
import ChatCard from '../components/ChatCard.jsx'
import EventFormModal from '../components/EventFormModal.jsx'
import StatTiles from '../components/StatTiles.jsx'
import TaskFormModal from '../components/TaskFormModal.jsx'
import { ApiError, apiGet, apiPatch } from '../lib/api.js'
import { addDays, startOfWeek, toLocalDateString } from '../lib/dates.js'
import { saveErrorMessage } from '../lib/forms.js'
import { WEEK_LABELS } from '../lib/labels.js'
import { toPlanItems, weekStats } from '../lib/planItems.js'

function startOfToday() {
  const now = new Date()
  return new Date(now.getFullYear(), now.getMonth(), now.getDate())
}

function eventsPath(first, last) {
  return `/events?start=${first}&end=${last}`
}

// Brak semestru: backend może odpowiedzieć 409 (albo `[]`); to nie jest błąd.
async function loadWeeks() {
  try {
    return await apiGet('/semester/weeks')
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) return []
    throw error
  }
}

export default function PlanPage() {
  const [today] = useState(startOfToday)
  const [view, setView] = useState('week')
  const [anchor, setAnchor] = useState(today)
  const [events, setEvents] = useState([])
  const [currentWeekEvents, setCurrentWeekEvents] = useState([])
  const [tasks, setTasks] = useState([])
  const [weeks, setWeeks] = useState([])
  const [error, setError] = useState(null)
  // Otwarte okno formularza: { type: 'event' | 'task', value?: obiekt z API }.
  const [modal, setModal] = useState(null)

  // Zakres jako napisy, żeby zależności efektu były stabilne.
  const todayWeekStart = toLocalDateString(startOfWeek(today))
  const todayWeekEnd = toLocalDateString(addDays(startOfWeek(today), 6))
  const rangeStart = toLocalDateString(view === 'day' ? anchor : startOfWeek(anchor))
  const rangeEnd = toLocalDateString(
    view === 'day' ? anchor : addDays(startOfWeek(anchor), 6),
  )

  const fetchAll = useCallback(
    () =>
      Promise.all([
        apiGet(eventsPath(rangeStart, rangeEnd)),
        apiGet(eventsPath(todayWeekStart, todayWeekEnd)),
        apiGet('/tasks'),
        loadWeeks(),
      ]),
    [rangeStart, rangeEnd, todayWeekStart, todayWeekEnd],
  )

  const apply = useCallback(([visible, current, allTasks, allWeeks]) => {
    setEvents(visible)
    setCurrentWeekEvents(current)
    setTasks(allTasks)
    setWeeks(allWeeks)
    setError(null)
  }, [])

  // Licznik zapytań: odpowiedź starszego wczytania nie nadpisuje nowszej
  // (np. po zapisie formularza i jednoczesnej zmianie tygodnia).
  const requestId = useRef(0)

  const refresh = useCallback(async () => {
    const id = ++requestId.current
    try {
      const data = await fetchAll()
      if (id === requestId.current) apply(data)
    } catch (loadError) {
      if (id === requestId.current) {
        setError(`Nie udało się wczytać planu: ${loadError.message}`)
      }
    }
  }, [fetchAll, apply])

  useEffect(() => {
    const id = ++requestId.current
    fetchAll()
      .then((data) => {
        if (id === requestId.current) apply(data)
      })
      .catch((loadError) => {
        if (id === requestId.current) {
          setError(`Nie udało się wczytać planu: ${loadError.message}`)
        }
      })
    return () => {
      requestId.current += 1
    }
  }, [fetchAll, apply])

  const items = useMemo(() => toPlanItems(events, tasks), [events, tasks])
  const stats = weekStats(currentWeekEvents, tasks, today)
  const currentLabel = weeks.find((week) => week.week_start === todayWeekStart)?.label
  const labelText = currentLabel && currentLabel !== 'off' ? WEEK_LABELS[currentLabel] : null

  const shift = (direction) => setAnchor(addDays(anchor, direction * (view === 'day' ? 1 : 7)))

  const closeModal = useCallback(() => setModal(null), [])

  const toggleTask = async (task) => {
    try {
      await apiPatch(`/tasks/${task.id}`, { status: task.status === 'done' ? 'todo' : 'done' })
      await refresh()
    } catch (toggleError) {
      setError(saveErrorMessage(toggleError))
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Cześć! 👋</h1>
        <p className="text-muted">
          Oto Twój plan na ten tydzień{labelText ? ` (${labelText})` : ''}.
        </p>
      </div>
      <StatTiles stats={stats} />
      <div className="grid gap-6 lg:grid-cols-[1fr_2fr]">
        <ChatCard onPlanChanged={refresh} events={[...events, ...currentWeekEvents]} />
        <CalendarCard
          view={view}
          anchor={anchor}
          today={today}
          items={items}
          tasks={tasks}
          error={error}
          onViewChange={setView}
          onShift={shift}
          onToday={() => setAnchor(today)}
          onToggleTask={toggleTask}
          onItemClick={(item) => setModal({ type: item.type, value: item.source })}
          onTaskClick={(task) => setModal({ type: 'task', value: task })}
          onAddEvent={() => setModal({ type: 'event' })}
          onAddTask={() => setModal({ type: 'task' })}
        />
      </div>
      {modal?.type === 'event' && (
        <EventFormModal
          event={modal.value}
          defaultDate={anchor}
          onClose={closeModal}
          onSaved={refresh}
        />
      )}
      {modal?.type === 'task' && (
        <TaskFormModal task={modal.value} onClose={closeModal} onSaved={refresh} />
      )}
    </div>
  )
}
