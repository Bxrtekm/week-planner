const NO_CONNECTION = 'Brak połączenia z aplikacją'

function parseBlock(block) {
  let type = 'message'
  const dataLines = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) type = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).replace(/^ /, ''))
  }
  if (dataLines.length === 0) return null
  try {
    return { type, data: JSON.parse(dataLines.join('\n')) }
  } catch {
    return null
  }
}

// Wyciąga z bufora kompletne zdarzenia SSE (rozdzielone pustą linią);
// niedokończone zdarzenie zostaje w `rest` do następnego fragmentu.
export function parseSseChunk(buffer) {
  const normalized = buffer.replace(/\r\n/g, '\n')
  const blocks = normalized.split('\n\n')
  const rest = blocks.pop()
  const events = blocks.map(parseBlock).filter(Boolean)
  return { events, rest }
}

async function responseError(response) {
  try {
    const body = await response.json()
    if (typeof body?.detail === 'string' && body.detail) return body.detail
  } catch {
    // odpowiedź bez JSON-a: zostaje komunikat z kodem
  }
  return `HTTP ${response.status}`
}

// Wysyła wiadomość i przekazuje zdarzenia strumienia do `onEvent`.
// Błędy (503, sieć) też trafiają jako zdarzenie `error`; funkcja nie rzuca.
export async function streamChat(content, { onEvent, signal } = {}) {
  const emit = (event) => onEvent?.(event)
  try {
    const response = await fetch('/api/chat/messages', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content }),
      signal,
    })
    if (!response.ok) {
      emit({
        type: 'error',
        data: { message: await responseError(response), status: response.status },
      })
      return
    }
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    for (;;) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const parsed = parseSseChunk(buffer)
      buffer = parsed.rest
      parsed.events.forEach(emit)
    }
    buffer += decoder.decode()
    parseSseChunk(`${buffer}\n\n`).events.forEach(emit)
  } catch (error) {
    if (error?.name === 'AbortError') return
    emit({ type: 'error', data: { message: NO_CONNECTION } })
  }
}

// Treść pola po błędzie. Kod HTTP = wiadomość odrzucona przed zapisem (np. limit),
// więc tekst wraca do pola; bez kodu wiadomość zwykle jest już w rozmowie.
export function inputAfterError(current, sent, error) {
  return error.status ? current || sent : current
}
