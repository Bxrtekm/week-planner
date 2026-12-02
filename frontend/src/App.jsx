import { useState } from 'react'
import Header from './components/Header.jsx'
import PlanPage from './pages/PlanPage.jsx'
import TimetablePage from './pages/TimetablePage.jsx'
import SettingsPage from './pages/SettingsPage.jsx'

export default function App() {
  const [screen, setScreen] = useState('plan')

  return (
    <div className="min-h-screen bg-background text-foreground">
      <Header screen={screen} onNavigate={setScreen} />
      <main className="mx-auto max-w-6xl p-6">
        {screen === 'plan' && <PlanPage />}
        {screen === 'timetable' && <TimetablePage />}
        {screen === 'settings' && <SettingsPage />}
      </main>
    </div>
  )
}
