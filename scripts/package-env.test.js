const assert = require('node:assert/strict')
const { test } = require('node:test')
const { parseEnv } = require('node:util')
const { packageEnv } = require('./package-env')

test('do paczki trafiają tylko klucz i model', () => {
  const { content, hasKey } = packageEnv(
    'GEMINI_API_KEY="abc-123"\nGEMINI_MODEL=gemini-x\nDATABASE_URL=sqlite:///dev.db\nBACKEND_PORT=9000\n',
  )
  assert.equal(hasKey, true)
  assert.deepEqual({ ...parseEnv(content) }, {
    GEMINI_API_KEY: 'abc-123',
    GEMINI_MODEL: 'gemini-x',
  })
})

test('pusty albo brakujący klucz oznacza brak klucza', () => {
  assert.equal(packageEnv('GEMINI_API_KEY=""\nGEMINI_MODEL=""\n').hasKey, false)
  assert.equal(packageEnv('GEMINI_API_KEY="  "\n').hasKey, false)
  assert.deepEqual(packageEnv(''), { content: '', hasKey: false })
})
