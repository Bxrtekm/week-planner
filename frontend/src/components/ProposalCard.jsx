import { Button } from './ui.jsx'
import { isDeleteProposal, proposalTitle, statusLabel } from '../lib/proposals.js'
import { planRows, unplacedText } from '../lib/schedulePlan.js'

function PlanDetails({ payload }) {
  const missing = unplacedText(payload)
  return (
    <div className="mt-1 space-y-0.5">
      <ul className="space-y-0.5">
        {planRows(payload).map((row) => (
          <li key={`${row.time}-${row.title}`} className="flex gap-2">
            <span className="shrink-0 tabular-nums text-muted">{row.time}</span>
            <span>
              {row.title}
              {row.afterDeadline && (
                <span className="ml-1 text-xs font-medium text-amber-800 dark:text-amber-300">⚠ po terminie</span>
              )}
            </span>
          </li>
        ))}
      </ul>
      {missing && <p className="text-xs text-muted">{missing}</p>}
    </div>
  )
}

const STATUS_CLASSES = {
  applied: 'text-emerald-700 dark:text-emerald-300',
  rejected: 'text-muted',
  failed: 'text-danger',
}

export default function ProposalCard({
  proposal,
  busy = false,
  onApply,
  onReject,
}) {
  const pending = proposal.status === 'pending'
  const danger = isDeleteProposal(proposal.kind)
  const isPlan = proposal.kind === 'schedule_plan'
  const cardClasses = danger ? 'border-red-200 bg-red-50 dark:border-red-900 dark:bg-red-950/50' : 'border-border bg-secondary/50'
  return (
    <div className={`rounded-lg border p-3 text-sm ${cardClasses}`}>
      <p className={`font-medium ${danger ? 'text-red-700 dark:text-red-300' : ''}`}>
        {proposalTitle(proposal.kind, proposal.payload)}
      </p>
      {isPlan ? (
        <PlanDetails payload={proposal.payload} />
      ) : (
        <p className="mt-0.5 text-muted">{proposal.summary}</p>
      )}
      {pending ? (
        <div className="mt-2 flex justify-end gap-2">
          <Button variant="outline" className="px-3 py-1" disabled={busy} onClick={onReject}>
            Odrzuć
          </Button>
          <Button className="px-3 py-1" disabled={busy} onClick={onApply}>
            {isPlan ? 'Zatwierdź plan' : 'Zatwierdź'}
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
