const { parseEnv } = require('node:util')

const PACKAGED_KEYS = ['GEMINI_API_KEY', 'GEMINI_MODEL']

// Z treści `backend/.env` wybiera to, co trafia do paczki: klucz i model. Reszta
// (np. DATABASE_URL) dotyczy tylko komputera dewelopera.
function packageEnv(text) {
  const values = parseEnv(text)
  const content = PACKAGED_KEYS.filter((key) => values[key]?.trim())
    .map((key) => `${key}='${values[key].trim()}'\n`)
    .join('')
  return { content, hasKey: Boolean(values.GEMINI_API_KEY?.trim()) }
}

module.exports = { packageEnv }
