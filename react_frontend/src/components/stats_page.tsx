import '../styles/buttons.css'
import '../styles/stats.css'
import type { StatsByTier } from '../captcha/stats.ts'
import StatsTable from './stats_table.tsx'

type StatsPageProps = {
  stats: StatsByTier
  onBack: () => void
  onReset: () => void
}

export default function StatsPage({ stats, onBack, onReset }: StatsPageProps) {
  return (
    <div className="stats-page">
      <h2 className="stats-page__title">Stats</h2>
      <StatsTable stats={stats} />
      <div className="stats-page__actions">
        <button className="btn btn-primary" onClick={onBack}>
          Back to captcha
        </button>
        <button className="btn btn-danger" onClick={onReset}>
          Reset stats table
        </button>
      </div>
    </div>
  )
}
