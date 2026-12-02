import { useEffect, useState } from 'react'
import Header from './components/Header.jsx'
import SettingsPage from './pages/SettingsPage.jsx'
import { apiGet } from './lib/api.js'

export default function App() {
  const [screen, setScreen] = useState('plan')
  const [backend, setBackend] = useState({ state: 'loading' })

  useEffect(() => {
    apiGet('/health')
      .then(() => setBackend({ state: 'ok' }))
      .catch((error) => setBackend({ state: 'error', message: error.message }))
  }, [])

  return (
    <div className="min-h-screen bg-background text-foreground">
      <Header screen={screen} onNavigate={setScreen} />
      <main className="mx-auto max-w-6xl p-6">
        {screen === 'plan' && (
          <div className="space-y-2">
            <p className="text-muted">Plan tygodnia pojawi się tutaj.</p>
            <BackendStatus backend={backend} />
          </div>
        )}
        {screen === 'timetable' && <p className="text-muted">Plan zajęć pojawi się tutaj.</p>}
        {screen === 'settings' && <SettingsPage />}
      </main>
    </div>
  )
}

function BackendStatus({ backend }) {
  if (backend.state === 'ok') {
    return <p className="font-medium text-emerald-600">Backend: połączono ✓</p>
  }
  if (backend.state === 'error') {
    return (
      <p className="font-medium text-red-600">
        Backend: brak połączenia ({backend.message})
      </p>
    )
  }
  return <p className="text-muted">Łączenie z backendem…</p>
}
