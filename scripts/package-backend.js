// Pakuje backend PyInstallerem: `npm run package:backend` (najpierw buduje frontend).
// Wynik: backend/dist/week-planner-backend/week-planner-backend(.exe).
const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')

const backendDir = path.join(__dirname, '..', 'backend')
const relative = process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python'
const python = path.join(backendDir, '.venv', relative)

if (!fs.existsSync(python)) {
  console.error('Nie znaleziono backend/.venv — wykonaj kroki z README, sekcja Backend.')
  process.exit(1)
}

// `.env` z kluczem Gemini jest dołączany do paczki (patrz week-planner-backend.spec).
if (!fs.existsSync(path.join(backendDir, '.env'))) {
  console.warn('Brak backend/.env — aplikacja będzie bez klucza Gemini.')
}

const result = spawnSync(
  python,
  ['-m', 'PyInstaller', '--noconfirm', '--clean', 'week-planner-backend.spec'],
  { cwd: backendDir, stdio: 'inherit' },
)
if (result.error) {
  console.error(`Nie udało się uruchomić PyInstallera: ${result.error.message}`)
  process.exit(1)
}
process.exit(result.status ?? 1)
