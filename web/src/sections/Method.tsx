import { date, type Summary } from '../data'

export function Method({ summary }: { summary: Summary }) {
  const { low, well } = summary.cutoffs
  return (
    <footer id="method" className="method" aria-labelledby="method-title">
      <div className="container method-grid">
        <div className="method-heading">
          <h2 id="method-title">Method</h2>
        </div>
        <div className="method-body">
          <ul className="method-list">
            <li>An unofficial pilot written for the OpenSSF BEAR mentorship. It is not an OpenSSF or Linux Foundation publication. Data collected on {date(summary.collected)}.</li>
            <li>The sample is the top 5,000 packages by downloads and the top 5,000 by dependent repositories in npm, PyPI and Cargo from ecosyste.ms. Maven and Go come from a smaller run on 14 December.</li>
            <li>Dependency trees and repository links come from deps.dev, scores from the public OpenSSF Scorecard API, and advisories from OSV.</li>
            <li>Below {low} is weak and {well} or more is well scored. Both cutoffs are mine. One project per repository, and a project's own repository is left out of its dependencies.</li>
            <li>Intervals are 2,000-round bootstrap intervals of the median (seed 2027).</li>
            <li>A low score reflects missing practices that Scorecard can see. It does not show that a package is unsafe. Only advisories already public in OSV are used.</li>
            <li>Code, data and the reports behind every number are in <a href={summary.repo_url}>the repository</a>. <code>make reproduce</code> rebuilds them.</li>
          </ul>
        </div>
      </div>
    </footer>
  )
}
