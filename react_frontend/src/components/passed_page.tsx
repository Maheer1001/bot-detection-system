import '../styles/buttons.css'
import '../styles/captchas.css'
import type { StatsByTier } from '../captcha/stats.ts'
import { tierTitle, type TierId } from '../captcha/tiers.ts'
import StatsTable from './stats_table.tsx'

type PassedPageProps = {
  passedTierId: TierId | null
  stats: StatsByTier
  continueLabel: string
  onContinue: () => void
}

export default function PassedPage({
  passedTierId,
  stats,
  continueLabel,
  onContinue,
}: PassedPageProps) {
  return (
    <div className="passed-page">
      <p>{passedTierId ? tierTitle(passedTierId) : 'Captcha'} captcha passed.</p>
      <StatsTable stats={stats} />
      <button className="btn btn-primary" onClick={onContinue}>
        {continueLabel}
      </button>
    </div>
  )
}
