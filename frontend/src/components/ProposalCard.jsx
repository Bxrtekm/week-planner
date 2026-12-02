import { Button } from './ui.jsx'
import { isDeleteProposal, proposalTitle, statusLabel } from '../lib/proposals.js'

const STATUS_CLASSES = {
  applied: 'text-emerald-700',
  rejected: 'text-muted',
  failed: 'text-red-600',
}

export default function ProposalCard({
  proposal,
  busy = false,
  onApply,
  onReject,
}) {
  const pending = proposal.status === 'pending'
  const danger = isDeleteProposal(proposal.kind)
  const cardClasses = danger ? 'border-red-200 bg-red-50' : 'border-border bg-secondary/50'
  return (
    <div className={`rounded-lg border p-3 text-sm ${cardClasses}`}>
      <p className={`font-medium ${danger ? 'text-red-700' : ''}`}>
        {proposalTitle(proposal.kind, proposal.payload)}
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
