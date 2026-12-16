const path = require('node:path')
const { app, BrowserWindow, dialog, nativeTheme } = require('electron')
const {
  ensureBackend,
  findFreePort,
  startPackagedBackend,
  stopBackend,
} = require('./backend')

// `||`, a nie `??`: pusta zmienna (BACKEND_PORT=) też oznacza port domyślny.
const BACKEND_PORT = Number(process.env.BACKEND_PORT || 8000)
const FRONTEND_URL = 'http://127.0.0.1:5173'
const backendDir = path.join(__dirname, '..', 'backend')

// Tryb produkcyjny: spakowany backend na wolnym porcie serwuje też frontend.
// W zainstalowanej aplikacji backend leży w `resources/backend`, a przy próbie
// z repozytorium (`npm run start:prod -w electron`) w `backend/dist`.
const production = app.isPackaged || process.argv.includes('--prod')
const packagedBackend = path.join(
  app.isPackaged
    ? path.join(process.resourcesPath, 'backend')
    : path.join(backendDir, 'dist', 'week-planner-backend'),
  process.platform === 'win32' ? 'week-planner-backend.exe' : 'week-planner-backend',
)

// Katalog danych zainstalowanej aplikacji: %APPDATA%\Week Planner.
if (app.isPackaged && !app.commandLine.hasSwitch('user-data-dir')) {
  app.setPath('userData', path.join(app.getPath('appData'), 'Week Planner'))
}

// Druga kopia startowałaby drugi backend na tej samej bazie; zamiast tego pokazuje
// okno pierwszej. `npm run dev` może działać obok zainstalowanej aplikacji.
const duplicate = production && !app.requestSingleInstanceLock()
if (duplicate) app.quit()
let mainWindow = null
app.on('second-instance', () => {
  if (!mainWindow) return // pierwsza kopia jeszcze się uruchamia
  if (mainWindow.isMinimized()) mainWindow.restore()
  mainWindow.focus()
})

// Zwraca adres, który ma otworzyć okno.
async function startBackend() {
  if (!production) {
    await ensureBackend({ port: BACKEND_PORT, backendDir })
    return FRONTEND_URL
  }
  const port = await findFreePort()
  await startPackagedBackend({
    port,
    executable: packagedBackend,
    dataDir: app.getPath('userData'),
  })
  return `http://127.0.0.1:${port}/`
}

function createWindow(url) {
  const window = new BrowserWindow({
    width: 1280,
    height: 800,
    title: 'Week Planner',
    // Tło do czasu wczytania strony (kolory `background` z frontend/src/styles.css).
    backgroundColor: nativeTheme.shouldUseDarkColors ? '#14121f' : '#fbfaff',
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
    },
  })
  window.loadURL(url)
  mainWindow = window
  window.on('closed', () => {
    mainWindow = null
  })
}

let quitting = false
app.on('before-quit', () => {
  quitting = true
})

app.whenReady().then(async () => {
  if (duplicate) return
  let url
  try {
    url = await startBackend()
  } catch (error) {
    // Ctrl+C w trakcie startu też przerywa backend — wtedy zamykamy się bez okna błędu.
    if (quitting) return
    dialog.showErrorBox('Nie udało się uruchomić backendu', error.message)
    stopBackend()
    // Kod 1, żeby `npm run dev` zgłosił porażkę.
    app.exit(1)
    return
  }
  if (!quitting) createWindow(url)
})

app.on('window-all-closed', () => app.quit())
app.on('will-quit', stopBackend)

// Ctrl+C w terminalu z `npm run dev` ma zamknąć aplikację razem z backendem.
for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => app.quit())
}
