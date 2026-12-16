// Motyw interfejsu: wybór użytkownika (`light` / `dark` / `system`) trafia jako
// `data-theme` na <html>, a kolory wynikają z niego w `styles.css`.
export const THEMES = [
  { value: 'light', label: 'Jasny' },
  { value: 'dark', label: 'Ciemny' },
  { value: 'system', label: 'Systemowy' },
]

const LOAD_TIMEOUT_MS = 2000

export function resolveTheme(choice, systemDark) {
  if (choice === 'light' || choice === 'dark') return choice
  return systemDark ? 'dark' : 'light'
}

export function createTheme({ root, media }) {
  let choice = 'system'
  const paint = () => {
    root.dataset.theme = resolveTheme(choice, media.matches)
  }
  media.addEventListener('change', paint)
  return {
    current: () => choice,
    apply(next) {
      choice = THEMES.some(({ value }) => value === next) ? next : 'system'
      paint()
    },
  }
}

let instance = null

// Motyw tej strony; tworzony przy pierwszym użyciu, bo testy działają bez okna.
export function pageTheme() {
  instance ??= createTheme({
    root: document.documentElement,
    media: window.matchMedia('(prefers-color-scheme: dark)'),
  })
  return instance
}

// Pobiera zapisany motyw przed pierwszym renderowaniem, żeby aplikacja nie pokazała
// się najpierw w innym (puste okno ma do tego czasu motyw systemu). Wybór jest w backendzie, nie w localStorage: spakowana aplikacja startuje
// na losowym porcie, a localStorage jest osobne dla każdego adresu.
export async function loadTheme(fetchTheme, apply, timeoutMs = LOAD_TIMEOUT_MS) {
  apply('system')
  // Po czasie aplikacja już działa; spóźniona odpowiedź nadpisałaby wybór użytkownika.
  let expired = false
  const saved = fetchTheme()
    .then(({ theme }) => {
      if (!expired) apply(theme)
    })
    .catch(() => {}) // zostaje motyw systemu
  await Promise.race([saved, new Promise((resolve) => setTimeout(resolve, timeoutMs))])
  expired = true
}
