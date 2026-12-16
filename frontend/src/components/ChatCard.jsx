import { Sparkles } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, apiGet, apiPost } from '../lib/api.js'
import { boldParts } from '../lib/messageText.js'
import { inputAfterError, streamChat } from '../lib/sse.js'
import ProposalCard from './ProposalCard.jsx'
import { Button, Card } from './ui.jsx'

const GREETING = 'Cześć! W czym pomóc przy planie na ten tydzień?'
const NO_KEY =
  'Brak klucza Gemini. Dodaj GEMINI_API_KEY w pliku backend/.env i uruchom aplikację ponownie.'
const NO_CONNECTION = 'Brak połączenia z aplikacją'

const BULLET = /^\s*[-*•]\s+/
const NUMBERED = /^\s*\d+[.)]\s+/

function Line({ text }) {
  return boldParts(text).map((part, index) =>
    part.bold ? <strong key={index}>{part.text}</strong> : part.text,
  )
}

// Tekst wiadomości: akapity (puste linie), proste listy i pogrubienia.
function MessageText({ text }) {
  const blocks = text.split(/\n{2,}/).filter((block) => block.trim() !== '')
  return (
    <div className="space-y-2">
      {blocks.map((block, index) => {
        const lines = block.split('\n').filter((line) => line.trim() !== '')
        if (lines.every((line) => BULLET.test(line))) {
          return (
            <ul key={index} className="list-disc space-y-0.5 pl-5">
              {lines.map((line, i) => (
                <li key={i}>
                  <Line text={line.replace(BULLET, '')} />
                </li>
              ))}
            </ul>
          )
        }
        if (lines.every((line) => NUMBERED.test(line))) {
          return (
            <ol key={index} className="list-decimal space-y-0.5 pl-5">
              {lines.map((line, i) => (
                <li key={i}>
                  <Line text={line.replace(NUMBERED, '')} />
                </li>
              ))}
            </ol>
          )
        }
        return (
          <p key={index} className="whitespace-pre-line">
            <Line text={lines.join('\n')} />
          </p>
        )
      })}
    </div>
  )
}

function Bubble({ role, children }) {
  const mine = role === 'user'
  return (
    <div className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
      <div
        className={`max-w-[90%] rounded-xl px-3 py-2 text-sm ${
          mine ? 'bg-primary text-white' : 'bg-secondary text-foreground'
        }`}
      >
        {children}
      </div>
    </div>
  )
}

const errorText = (error) => (error instanceof TypeError ? NO_CONNECTION : error.message)

export default function ChatCard({ onPlanChanged, reloadKey = 0 }) {
  const [chat, setChat] = useState(null) // { configured, messages }
  const [loadError, setLoadError] = useState(null)
  const [streaming, setStreaming] = useState(false)
  const [pendingUser, setPendingUser] = useState(null)
  const [liveText, setLiveText] = useState('')
  const [streamError, setStreamError] = useState(null)
  const [busyIds, setBusyIds] = useState(() => new Set())
  const [actionError, setActionError] = useState(null)
  const [input, setInput] = useState('')
  const listRef = useRef(null)
  const abortRef = useRef(null)

  const load = useCallback(async () => {
    try {
      const data = await apiGet('/chat')
      setChat(data)
      setLoadError(null)
    } catch (error) {
      setLoadError(errorText(error))
    }
  }, [])

  useEffect(() => {
    let active = true
    apiGet('/chat')
      .then((data) => {
        if (active) setChat(data)
      })
      .catch((error) => {
        if (active) setLoadError(errorText(error))
      })
    return () => {
      active = false
    }
  }, [])

  // Karta planu z przycisków na stronie planu trafia do rozmowy po stronie
  // backendu; zmiana `reloadKey` pobiera rozmowę ponownie.
  useEffect(() => {
    if (reloadKey === 0) return undefined
    let active = true
    apiGet('/chat')
      .then((data) => {
        if (active) {
          setChat(data)
          setLoadError(null)
        }
      })
      .catch((error) => {
        if (active) setLoadError(errorText(error))
      })
    return () => {
      active = false
    }
  }, [reloadKey])

  useEffect(() => () => abortRef.current?.abort(), [])

  useEffect(() => {
    const list = listRef.current
    if (list) list.scrollTop = list.scrollHeight
  }, [chat, liveText, pendingUser, streaming])

  const send = async () => {
    const content = input.trim()
    if (!content || streaming) return
    const controller = new AbortController()
    abortRef.current = controller
    setInput('')
    setStreamError(null)
    setActionError(null)
    setPendingUser(content)
    setLiveText('')
    setStreaming(true)
    await streamChat(content, {
      signal: controller.signal,
      onEvent: ({ type, data }) => {
        if (type === 'text') {
          setLiveText((text) => text + data.text)
        } else if (type === 'error') {
          setStreamError(data.message)
          setInput((current) => inputAfterError(current, content, data))
          if (data.status === 503) {
            setChat((current) => current && { ...current, configured: false })
          }
        }
      },
    })
    if (controller.signal.aborted) return
    // Po `done` albo `error` id i statusy propozycji bierzemy z serwera.
    await load()
    setStreaming(false)
    setPendingUser(null)
    setLiveText('')
  }

  const newConversation = async () => {
    if (streaming) return
    try {
      await apiPost('/chat/new')
      setStreamError(null)
      setActionError(null)
      await load()
    } catch (error) {
      setActionError(errorText(error))
    }
  }

  const setBusy = (id, busy) =>
    setBusyIds((current) => {
      const next = new Set(current)
      if (busy) next.add(id)
      else next.delete(id)
      return next
    })

  const replaceProposal = (updated) =>
    setChat((current) => ({
      ...current,
      messages: current.messages.map((message) => ({
        ...message,
        proposals: message.proposals.map((p) => (p.id === updated.id ? updated : p)),
      })),
    }))

  // Zwraca true, gdy zapytanie się powiodło.
  const resolve = async (proposal, action) => {
    setBusy(proposal.id, true)
    setActionError(null)
    try {
      const updated = await apiPost(`/proposals/${proposal.id}/${action}`)
      replaceProposal(updated)
      if (action === 'apply' && updated.status === 'applied') onPlanChanged?.()
      return true
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        setActionError(error.message)
        await load()
      } else {
        setActionError(errorText(error))
      }
      return false
    } finally {
      setBusy(proposal.id, false)
    }
  }

  const applyAll = async (pending) => {
    for (const proposal of pending) {
      if (!(await resolve(proposal, 'apply'))) break
    }
  }

  const configured = chat?.configured !== false
  const messages = chat?.messages ?? []
  const empty = chat !== null && messages.length === 0 && !pendingUser
  const anyBusy = busyIds.size > 0

  return (
    // Najwyżej wysokość okna: długa rozmowa przewija się w karcie, a pole zostaje widoczne.
    <Card className="flex h-full max-h-[calc(100vh-3rem)] min-h-96 flex-col">
      <div className="flex items-center gap-2">
        <span className="flex size-8 items-center justify-center rounded-lg bg-gradient-to-br from-primary to-primary-2 text-white">
          <Sparkles className="size-4" aria-hidden="true" />
        </span>
        <h2 className="font-semibold">Asystent</h2>
        <span className="rounded-full bg-secondary px-2 py-0.5 text-xs text-muted">
          AI · Gemini
        </span>
        <Button
          variant="ghost"
          className="ml-auto px-2 py-1 text-xs"
          disabled={streaming}
          onClick={newConversation}
        >
          Nowa rozmowa
        </Button>
      </div>

      <div ref={listRef} aria-live="polite" className="mt-4 min-h-0 flex-1 space-y-3 overflow-y-auto">
        {loadError && (
          <p role="alert" className="text-sm text-danger">
            Nie udało się wczytać rozmowy: {loadError}
          </p>
        )}
        {empty && <Bubble role="assistant">{GREETING}</Bubble>}
        {messages.map((message) => {
          const pending = message.proposals.filter((p) => p.status === 'pending')
          return (
            <div key={message.id} className="space-y-2">
              {message.content && (
                <Bubble role={message.role}>
                  <MessageText text={message.content} />
                </Bubble>
              )}
              {message.proposals.map((proposal) => (
                <ProposalCard
                  key={proposal.id}
                  proposal={proposal}
                  busy={anyBusy}
                  onApply={() => resolve(proposal, 'apply')}
                  onReject={() => resolve(proposal, 'reject')}
                />
              ))}
              {pending.length >= 2 && (
                <div className="flex justify-end">
                  <Button
                    variant="outline"
                    className="px-3 py-1"
                    disabled={anyBusy}
                    onClick={() => applyAll(pending)}
                  >
                    Zatwierdź wszystkie
                  </Button>
                </div>
              )}
            </div>
          )
        })}
        {pendingUser && (
          <Bubble role="user">
            <MessageText text={pendingUser} />
          </Bubble>
        )}
        {streaming && liveText && (
          <Bubble role="assistant">
            <MessageText text={liveText} />
          </Bubble>
        )}
        {streaming && !liveText && <p className="text-sm text-muted">Asystent pisze…</p>}
        {streamError && (
          <p role="alert" className="text-sm text-danger">
            {streamError}
          </p>
        )}
        {actionError && (
          <p role="alert" className="text-sm text-danger">
            {actionError}
          </p>
        )}
      </div>

      {configured ? (
        <input
          value={input}
          disabled={streaming || chat === null}
          placeholder="Napisz do asystenta…"
          aria-label="Napisz do asystenta"
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.nativeEvent.isComposing) {
              event.preventDefault()
              send()
            }
          }}
          className="mt-4 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm outline-none focus:border-primary disabled:cursor-not-allowed disabled:bg-secondary"
        />
      ) : (
        <p role="status" className="mt-4 rounded-lg bg-secondary px-3 py-2 text-sm text-muted">
          {NO_KEY}
        </p>
      )}
    </Card>
  )
}
