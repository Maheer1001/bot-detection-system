import '../styles/stats.css'
import type { StatsByTier } from '../captcha/stats.ts'
import { CAPTCHA_TIERS } from '../captcha/tiers.ts'

export default function StatsTable({ stats }: { stats: StatsByTier }) {
  return (
    <div className="stats-table-wrap">
      <table className="stats-table">
        <thead>
          <tr>
            <th>Tier</th>
            <th>Failed</th>
            <th>Successful</th>
            <th>Refreshes</th>
            <th>Errors</th>
          </tr>
        </thead>
        <tbody>
          {CAPTCHA_TIERS.map(({ id, title }) => (
            <tr key={id}>
              <td>{title}</td>
              <td>{stats[id].failed}</td>
              <td>{stats[id].successful}</td>
              <td>{stats[id].refreshes}</td>
              <td>{stats[id].errors}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
