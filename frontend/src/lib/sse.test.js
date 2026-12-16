import { afterEach, describe, expect, it, vi } from 'vitest'
import { inputAfterError, parseSseChunk, streamChat } from './sse.js'

describe('parseSseChunk', () => {
  it('czyta dwa zdarzenia w jednym fragmencie', () => {
    const buffer =
      'event: text\ndata: {"text":"Cześć"}\n\nevent: done\ndata: {"message_id":3}\n\n'
    expect(parseSseChunk(buffer)).toEqual({
      events: [
        { type: 'text', data: { text: 'Cześć' } },
        { type: 'done', data: { message_id: 3 } },
      ],
      rest: '',
    })
  })

  it('zostawia w rest zdarzenie rozcięte między fragmentami', () => {
    const first = parseSseChunk('event: text\ndata: {"text":"A"}\n\nevent: te')
    expect(first.events).toEqual([{ type: 'text', data: { text: 'A' } }])
    expect(first.rest).toBe('event: te')
    const second = parseSseChunk(`${first.rest}xt\ndata: {"text":"B"}\n\n`)
    expect(second.events).toEqual([{ type: 'text', data: { text: 'B' } }])
    expect(second.rest).toBe('')
  })

  it('czyta zdarzenie error z polskim komunikatem', () => {
    const { events } = parseSseChunk(
      'event: error\ndata: {"message":"Asystent jest niedostępny"}\n\n',
    )
    expect(events).toEqual([
      { type: 'error', data: { message: 'Asystent jest niedostępny' } },
    ])
  })
})

function streamResponse(chunks, init = {}) {
  const encoder = new TextEncoder()
  const body = new ReadableStream({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(encoder.encode(chunk)))
      controller.close()
    },
  })
  return new Response(body, { status: 200, ...init })
}

describe('streamChat', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('wysyła na względny adres i przekazuje zdarzenia ze strumienia', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      streamResponse(['event: text\ndata: {"te', 'xt":"Hej"}\n\nevent: done\ndata: {"message_id":1}\n\n']),
    )
    vi.stubGlobal('fetch', fetchMock)
    const onEvent = vi.fn()
    await streamChat('Cześć', { onEvent })
    expect(fetchMock.mock.calls[0][0]).toBe('/api/chat/messages')
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ content: 'Cześć' })
    expect(onEvent.mock.calls.map(([event]) => event)).toEqual([
      { type: 'text', data: { text: 'Hej' } },
      { type: 'done', data: { message_id: 1 } },
    ])
  })

  it('503 zamienia na zdarzenie error z detail', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: 'Brak klucza Gemini.' }), { status: 503 }),
      ),
    )
    const onEvent = vi.fn()
    await streamChat('x', { onEvent })
    expect(onEvent).toHaveBeenCalledWith({
      type: 'error',
      data: { message: 'Brak klucza Gemini.', status: 503 },
    })
  })

  it('błąd sieci to zdarzenie error „Brak połączenia z aplikacją”', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const onEvent = vi.fn()
    await streamChat('x', { onEvent })
    expect(onEvent).toHaveBeenCalledWith({
      type: 'error',
      data: { message: 'Brak połączenia z aplikacją' },
    })
  })
})

describe('inputAfterError', () => {
  it('przywraca wiadomość odrzuconą przed zapisem, np. przez limit', () => {
    expect(inputAfterError('', 'Zaplanuj jutro', { status: 429 })).toBe('Zaplanuj jutro')
  })

  it('nie nadpisuje tekstu wpisanego w międzyczasie', () => {
    expect(inputAfterError('Nowy', 'Stary', { status: 429 })).toBe('Nowy')
  })

  it('zapisanej wiadomości nie przywraca, żeby nie wysłać jej drugi raz', () => {
    expect(inputAfterError('', 'Zaplanuj jutro', { message: 'Brak internetu' })).toBe('')
  })
})
