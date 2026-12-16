const { spawn } = require('node:child_process')
const fs = require('node:fs')
const net = require('node:net')
const path = require('node:path')

const HEALTH_TIMEOUT_MS = 15000
// Pierwszy start po instalacji bywa wolny (antywirus skanuje nowe pliki).
const PACKAGED_HEALTH_TIMEOUT_MS = 60000
const HEALTH_INTERVAL_MS = 300
const STDERR_TAIL_LINES = 20

// Proces backendu uruchomiony przez Electron. Backend działający wcześniej
// (np. `uvicorn --reload` odpalony ręcznie) nie jest tu zapamiętywany.
let backendProcess = null

async function isHealthy(port) {
  try {
    const response = await fetch(`http://127.0.0.1:${port}/api/health`, {
      signal: AbortSignal.timeout(1000),
    })
    if (response.status !== 200) return false
    // Inny serwer na tym porcie też może zwrócić 200 — sprawdzamy znacznik.
    const body = await response.json()
    return body.app === 'week-planner'
  } catch {
    return false
  }
}

function pythonPath(backendDir) {
  const relative = process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python'
  return path.join(backendDir, '.venv', relative)
}

async function ensureBackend({ port, backendDir }) {
  if (await isHealthy(port)) {
    console.log(`[backend] używam działającego backendu na porcie ${port}`)
    return
  }

  const python = pythonPath(backendDir)
  if (!fs.existsSync(python)) {
    throw new Error(
      'Nie znaleziono backend/.venv — wykonaj kroki z README, sekcja Backend.',
    )
  }

  console.log(`[backend] uruchamiam uvicorn na porcie ${port}`)
  await launch(
    python,
    ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(port)],
    {
      port,
      cwd: backendDir,
      // Bez tego Python na Windowsie pisze stderr w stronie kodowej systemu (np. cp1250)
      // i polskie znaki w komunikatach błędów są nieczytelne.
      env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
    },
  )
}

// Ustawienia, których spakowany backend nie może przejąć z systemu: baza i frontend
// są w ustalonych miejscach, a klucz i model w paczce.
const OWN_SETTINGS = new Set([
  'BACKEND_PORT',
  'DATA_DIR',
  'DATABASE_URL',
  'FRONTEND_DIST',
  'GEMINI_API_KEY',
  'GEMINI_MODEL',
])

function packagedEnv(base, { port, dataDir }) {
  // Windows nie rozróżnia wielkości liter w nazwach zmiennych.
  const kept = Object.entries(base).filter(([name]) => !OWN_SETTINGS.has(name.toUpperCase()))
  return { ...Object.fromEntries(kept), BACKEND_PORT: String(port), DATA_DIR: dataDir }
}

// Dziennik backendu: zainstalowana aplikacja nie ma terminala. Poprzednie uruchomienie
// zostaje w `backend.old.log`. Problem z plikiem nie może zatrzymać aplikacji.
function openLog(dataDir) {
  let file = null
  try {
    fs.mkdirSync(dataDir, { recursive: true })
    const current = path.join(dataDir, 'backend.log')
    if (fs.existsSync(current)) fs.renameSync(current, path.join(dataDir, 'backend.old.log'))
    file = fs.openSync(current, 'w')
  } catch (error) {
    console.error(`[backend] brak dziennika: ${error.message}`)
  }
  return {
    write(text) {
      if (file === null) return
      try {
        fs.writeSync(file, text)
      } catch {
        // np. pełny dysk
      }
    },
    close() {
      if (file !== null) fs.closeSync(file)
      file = null
    },
  }
}

// Tryb produkcyjny: backend spakowany PyInstallerem (`npm run package:backend`),
// baza w `dataDir` (katalog danych użytkownika).
async function startPackagedBackend({ port, executable, dataDir }) {
  if (!fs.existsSync(executable)) {
    throw new Error(
      'Nie znaleziono spakowanego backendu — uruchom npm run package:backend.',
    )
  }
  console.log(`[backend] uruchamiam spakowany backend na porcie ${port}`)
  await launch(executable, [], {
    port,
    cwd: path.dirname(executable),
    env: packagedEnv(process.env, { port, dataDir }),
    log: openLog(dataDir),
    timeoutMs: PACKAGED_HEALTH_TIMEOUT_MS,
  })
}

// Wolny port na 127.0.0.1 wskazany przez system (nasłuch na porcie 0).
function findFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer()
    server.once('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address()
      server.close(() => resolve(port))
    })
  })
}

// Uruchamia proces backendu i czeka, aż /api/health odpowie.
async function launch(
  command,
  args,
  { port, cwd, env, log = null, timeoutMs = HEALTH_TIMEOUT_MS },
) {
  const child = spawn(command, args, {
    cwd,
    windowsHide: true,
    stdio: ['ignore', 'inherit', 'pipe'],
    env,
  })
  backendProcess = child

  // Backend loguje na stderr: przekazujemy go do terminala i trzymamy ogon do komunikatów błędów.
  const stderrTail = []
  child.stderr.setEncoding('utf8')
  child.stderr.on('data', (chunk) => {
    process.stderr.write(chunk)
    log?.write(chunk)
    stderrTail.push(...chunk.split(/\r?\n/).filter(Boolean))
    stderrTail.splice(0, Math.max(0, stderrTail.length - STDERR_TAIL_LINES))
  })
  const withTail = (message) =>
    stderrTail.length ? `${message}\n\n${stderrTail.join('\n')}` : message

  child.once('exit', () => {
    if (backendProcess === child) backendProcess = null
  })
  child.once('close', () => log?.close())

  await new Promise((resolve, reject) => {
    let settled = false
    const finish = (error) => {
      if (settled) return
      settled = true
      clearInterval(poll)
      clearTimeout(deadline)
      if (error) reject(error)
      else resolve()
    }

    child.once('error', (err) =>
      finish(new Error(`Nie udało się uruchomić backendu: ${err.message}`)),
    )
    child.once('exit', (code) =>
      finish(new Error(withTail(`Backend zakończył działanie (kod ${code}).`))),
    )
    const poll = setInterval(async () => {
      if (await isHealthy(port)) finish()
    }, HEALTH_INTERVAL_MS)
    const deadline = setTimeout(() => {
      stopBackend()
      finish(new Error(withTail(`Backend nie odpowiedział w ciągu ${timeoutMs / 1000} s.`)))
    }, timeoutMs)
  })
}

function stopBackend() {
  if (backendProcess) {
    backendProcess.kill()
    backendProcess = null
  }
}

module.exports = {
  ensureBackend,
  findFreePort,
  openLog,
  packagedEnv,
  startPackagedBackend,
  stopBackend,
}
