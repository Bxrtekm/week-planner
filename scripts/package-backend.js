// Pakuje backend PyInstallerem: `npm run package:backend` (najpierw buduje frontend).
// Wynik: backend/dist/week-planner-backend/week-planner-backend(.exe).
// `--require-key` (instalator): bez klucza Gemini budowanie się zatrzymuje.
const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')
const { packageEnv } = require('./package-env')

const backendDir = path.join(__dirname, '..', 'backend')
const relative = process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python'
const python = path.join(backendDir, '.venv', relative)

if (!fs.existsSync(python)) {
  console.error('Nie znaleziono backend/.venv — wykonaj kroki z README, sekcja Backend.')
  process.exit(1)
}

// Klucz i model z `backend/.env` trafiają do paczki przez plik tymczasowy
// (patrz week-planner-backend.spec), usuwany po zbudowaniu.
const envFile = path.join(backendDir, '.env')
const { content, hasKey } = packageEnv(
  fs.existsSync(envFile) ? fs.readFileSync(envFile, 'utf8') : '',
)
if (!hasKey) {
  if (process.argv.includes('--require-key')) {
    console.error('Brak GEMINI_API_KEY w backend/.env — instalator wymaga klucza Gemini.')
    process.exit(1)
  }
  console.warn('Brak GEMINI_API_KEY w backend/.env — aplikacja będzie bez klucza Gemini.')
}
const packageEnvDir = path.join(backendDir, 'build', 'package-env')
fs.mkdirSync(packageEnvDir, { recursive: true })
fs.writeFileSync(path.join(packageEnvDir, '.env'), content)

const result = spawnSync(
  python,
  ['-m', 'PyInstaller', '--noconfirm', '--clean', 'week-planner-backend.spec'],
  { cwd: backendDir, stdio: 'inherit' },
)
fs.rmSync(packageEnvDir, { recursive: true, force: true })
if (result.error) {
  console.error(`Nie udało się uruchomić PyInstallera: ${result.error.message}`)
  process.exit(1)
}
process.exit(result.status ?? 1)
