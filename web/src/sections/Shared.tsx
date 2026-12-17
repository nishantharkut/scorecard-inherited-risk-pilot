import { RepoLink } from '../components/RepoLink'
import { Section } from '../components/Section'
import { count, scoreText, type FingerprintGroup, type Summary } from '../data'

function FingerprintSquare({ check, value, cutoff }: { check: string; value: number | null; cutoff: number }) {
  const missing = value === null || value < 0
  const tone = missing ? 'missing' : value === 0 ? 'zero' : value < cutoff ? 'low' : 'sound'
  const label = missing ? `${check}: not run or not applicable` : `${check}: ${value} out of 10`
  return <span className={`fingerprint-square fingerprint-${tone}`} role="img" aria-label={label} title={label}>{missing ? '' : value}</span>
}

function Fingerprint({ group, checks, cutoff }: { group: FingerprintGroup; checks: string[]; cutoff: number }) {
  return (
    <div className="fingerprint-group">
      <h3>{group.label}</h3>
      <div className="table-scroll" tabIndex={0} role="region" aria-label={`${group.label} check fingerprints`}>
        <table className="fingerprint-table" aria-label={`${group.label} shared weak repositories`}>
          <thead>
            <tr>
              <th scope="col">Repository</th>
              <th scope="col">Projects</th>
              <th scope="col">Score</th>
              {checks.map((check) => <th scope="col" key={check} className="vertical-heading"><span>{check}</span></th>)}
            </tr>
          </thead>
          <tbody>
            {group.rows.map(([repository, projects, score, values]) => (
              <tr key={repository}>
                <th scope="row"><RepoLink repository={repository} /></th>
                <td>{count(projects)}</td>
                <td className="weak-text">{scoreText(score)}</td>
                {checks.map((check, index) => (
                  <td key={check}><FingerprintSquare check={check} value={values[index]} cutoff={cutoff} /></td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export function Shared({ summary }: { summary: Summary }) {
  const { checks, groups } = summary.shared_weak
  const cutoff = summary.cutoffs.low
  const top = groups[0].rows.length

  return (
    <Section
      id="shared"
      title="Shared repositories"
      copy={(
        <p className="section-copy">
          A few small libraries sit under hundreds of projects. These are the {top} weak repositories under the most projects, for npm and PyPI together and for Cargo, and all {top * groups.length} score 0 on CII-Best-Practices and SAST.
          A low score shows which practices Scorecard could not see, not that the code is unsafe, so a report should list the checks behind a score before it names a repository.
        </p>
      )}
      aside={(
        <div className="aside-summary">
          <div className="legend fingerprint-key" aria-label="Check score key">
            <span><i className="fingerprint-square fingerprint-zero" aria-hidden="true">0</i>0</span>
            <span><i className="fingerprint-square fingerprint-low" aria-hidden="true" />1 to {cutoff - 1}</span>
            <span><i className="fingerprint-square fingerprint-sound" aria-hidden="true" />{cutoff} or more</span>
            <span><i className="fingerprint-square fingerprint-missing" aria-hidden="true" />Not run or not applicable</span>
          </div>
        </div>
      )}
    >
      <figure className="section-figure">
        <div className="fingerprint-groups">
          {groups.map((group) => <Fingerprint key={group.label} group={group} checks={checks} cutoff={cutoff} />)}
        </div>
        <figcaption>Counts are root repositories. For Branch-Protection, a −1 is often inconclusive, for example a protected branch the public scan cannot read (<a href="https://github.com/ossf/wg-bear/issues/106">wg-bear #106</a>).</figcaption>
      </figure>
    </Section>
  )
}
