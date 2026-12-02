import { Button } from './ui.jsx'
import { proposalTitle, statusLabel } from '../lib/proposals.js'

const STATUS_CLASSES = {
  applied: 'text-emerald-700',
  rejected: 'text-muted',
  failed: 'text-red-600',
}

export default function ProposalCard({
  proposal,
  isClassOccurrence = false,
  busy = false,
  onApply,
  onReject,
}) {
  const pending = proposal.status === 'pending'
  return (
    <div className="rounded-lg border border-border bg-secondary/50 p-3 text-sm">
      <p className="font-medium">
        {proposalTitle(proposal.kind, proposal.payload, { isClassOccurrence })}
      </p>
      <p className="mt-0.5 text-muted">{proposal.summary}</p>
      {pending ? (
        <div className="mt-2 flex justify-end gap-2">
          <Button variant="outline" className="px-3 py-1" disabled={busy} onClick={onReject}>
            Odrzuć
          </Button>
          <Button className="px-3 py-1" disabled={busy} onClick={onApply}>
            Zatwierdź
          </Button>
        </div>
      ) : (
        <p className={`mt-2 text-xs font-medium ${STATUS_CLASSES[proposal.status] ?? ''}`}>
          {statusLabel(proposal.status, proposal.error)}
        </p>
      )}
    </div>
  )
}
