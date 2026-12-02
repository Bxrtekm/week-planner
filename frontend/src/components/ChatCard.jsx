import { Sparkles } from 'lucide-react'
import { Card } from './ui.jsx'

export default function ChatCard() {
  return (
    <Card className="flex h-full flex-col">
      <div className="flex items-center gap-2">
        <span className="flex size-8 items-center justify-center rounded-lg bg-gradient-to-br from-primary to-primary-2 text-white">
          <Sparkles className="size-4" aria-hidden="true" />
        </span>
        <h2 className="font-semibold">Asystent</h2>
        <span className="rounded-full bg-secondary px-2 py-0.5 text-xs text-muted">
          AI · wkrótce
        </span>
      </div>
      <p className="mt-4 flex-1 text-sm text-muted">
        Asystent AI pojawi się w kolejnej wersji aplikacji. Na razie plan prowadzisz ręcznie.
      </p>
      <input
        disabled
        placeholder="Napisz do asystenta…"
        aria-label="Napisz do asystenta"
        className="mt-4 w-full rounded-lg border border-border bg-secondary px-3 py-2 text-sm disabled:cursor-not-allowed"
      />
    </Card>
  )
}
