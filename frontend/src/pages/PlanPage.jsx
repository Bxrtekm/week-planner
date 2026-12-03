import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import CalendarCard from '../components/CalendarCard.jsx'
import ChatCard from '../components/ChatCard.jsx'
import EventFormModal from '../components/EventFormModal.jsx'
import StatTiles from '../components/StatTiles.jsx'
import TaskFormModal from '../components/TaskFormModal.jsx'
import { Button } from '../components/ui.jsx'
import { ApiError, apiGet, apiPatch, apiPost } from '../lib/api.js'
import { addDays, startOfWeek, toLocalDateString } from '../lib/dates.js'
import { saveErrorMessage } from '../lib/forms.js'
import { WEEK_LABELS } from '../lib/labels.js'
import { toPlanItems, weekStats } from '../lib/planItems.js'
import { hasMissedTasks } from '../lib/schedulePlan.js'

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
  const [chatReload, setChatReload] = useState(0)
  const [planning, setPlanning] = useState(false)
  const [planNote, setPlanNote] = useState(null)
  // Zegar do przycisku „Nie zdążyłem” (blok zadania mija w trakcie pracy).
  const [now, setNow] = useState(() => new Date())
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

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 60 * 1000)
    return () => clearInterval(timer)
  }, [])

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

  // Plan trafia do czatu jako karta; komunikat „brak zadań” zostaje przy przyciskach.
  const requestPlan = async (path, body) => {
    setPlanning(true)
    setPlanNote(null)
    try {
      const result = await apiPost(path, body)
      if (result?.message) setPlanNote(result.message)
      else setChatReload((n) => n + 1)
    } catch (planError) {
      setPlanNote(planError.message)
    } finally {
      setPlanning(false)
    }
  }

  // Dzień zaznaczony w kalendarzu, gdy to dziś albo przyszłość; inaczej dziś.
  const planDay = () =>
    requestPlan('/planning/day', { date: toLocalDateString(anchor < today ? today : anchor) })
  const catchUp = () => requestPlan('/planning/catch-up')
  const missed = hasMissedTasks(tasks, now)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Cześć! 👋</h1>
          <p className="text-muted">
            Oto Twój plan na ten tydzień{labelText ? ` (${labelText})` : ''}.
          </p>
        </div>
        <div className="flex flex-col items-end gap-1">
          <div className="flex gap-2">
            <Button variant="outline" disabled={planning} onClick={planDay}>
              🗓 Zaplanuj dzień
            </Button>
            <Button
              variant="outline"
              disabled={planning || !missed}
              title={missed ? undefined : 'Brak niewykonanych zadań z minionym terminem'}
              onClick={catchUp}
            >
              🔁 Nie zdążyłem
            </Button>
          </div>
          {planNote && (
            <p role="status" className="text-sm text-muted">
              {planNote}
            </p>
          )}
        </div>
      </div>
      <StatTiles stats={stats} />
      <div className="grid gap-6 lg:grid-cols-[1fr_2fr]">
        <ChatCard onPlanChanged={refresh} reloadKey={chatReload} />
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
