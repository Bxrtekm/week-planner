import { CalendarDays } from 'lucide-react'
import { Button } from './ui.jsx'

export default function Header({ screen, onNavigate }) {
  return (
    <header className="flex items-center justify-between border-b border-border bg-surface px-6 py-3">
      <div className="flex items-center gap-2 text-lg font-bold">
        <span className="flex size-8 items-center justify-center rounded-lg bg-gradient-to-br from-primary to-primary-2 text-white">
          <CalendarDays className="size-5" aria-hidden="true" />
        </span>
        Week Planner
      </div>
      <nav className="flex gap-2">
        {screen === 'plan' ? (
          <>
            <Button variant="outline" onClick={() => onNavigate('timetable')}>
              Plan zajęć
            </Button>
            <Button variant="ghost" onClick={() => onNavigate('settings')}>
              Ustawienia
            </Button>
          </>
        ) : (
          <Button variant="ghost" onClick={() => onNavigate('plan')}>
            ‹ Wróć do planu
          </Button>
        )}
      </nav>
    </header>
  )
}
