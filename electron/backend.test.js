const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { test } = require('node:test')
const { openLog, packagedEnv } = require('./backend')

test('spakowany backend nie przejmuje ustawień ze środowiska', () => {
  const env = packagedEnv(
    {
      PATH: 'C:\\Windows',
      DATABASE_URL: 'sqlite:///inna.db',
      FRONTEND_DIST: 'C:\\inny',
      Gemini_Api_Key: 'obcy',
      GEMINI_MODEL: 'obcy',
      DATA_DIR: 'C:\\inny',
      BACKEND_PORT: '8000',
    },
    { port: 5001, dataDir: 'C:\\Dane' },
  )
  assert.deepEqual(env, { PATH: 'C:\\Windows', BACKEND_PORT: '5001', DATA_DIR: 'C:\\Dane' })
})

test('dziennik zachowuje poprzednie uruchomienie', () => {
  const dir = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'wp-')), 'Zażółć dane')
  const read = (name) => fs.readFileSync(path.join(dir, name), 'utf8')
  for (const text of ['pierwszy', 'drugi', 'trzeci']) {
    const log = openLog(dir)
    log.write(text)
    log.close()
  }
  assert.equal(read('backend.log'), 'trzeci')
  assert.equal(read('backend.old.log'), 'drugi')
})
