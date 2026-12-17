import { StackedBar } from '../charts/StackedBar'
import { Section } from '../components/Section'
import { count, percent, precisePercent, share, type MissingGroup, type Summary } from '../data'

const stages = ['fill-sound', 'fill-sound-mid', 'fill-sound-soft', 'fill-none', 'fill-line']

function MissingBreakdown({ group }: { group: MissingGroup }) {
  const total = group.parts.reduce((sum, [, value]) => sum + value, 0)
  const [ok, failed] = group.trees
  const parts = group.parts.map(([label, value], index) => ({
    value: share(value, total), className: stages[index], label,
  }))
  const description = `${group.label}, ${count(total)} repositories looked up. ` + group.parts.map(([label, value]) =>
    `${count(value)} ${label} (${precisePercent(share(value, total))}).`,
  ).join(' ')

  return (
    <div className="missing-group">
      <h3>{group.label}</h3>
      <StackedBar parts={parts} description={description} />
      <ul className="missing-key">
        {group.parts.map(([label, value], index) => (
          <li key={label}>
            <span className={`legend-swatch ${stages[index]}`} aria-hidden="true" />
            <div><strong>{count(value)}</strong><span>{label}</span></div>
            <span>{precisePercent(share(value, total))}</span>
          </li>
        ))}
      </ul>
      <p className="missing-total"><strong>{count(total)}</strong> repositories looked up.</p>
      <p className="missing-trees">deps.dev did not resolve <strong>{count(failed)}</strong> of <strong>{count(ok + failed)}</strong> packages.</p>
    </div>
  )
}

export function Missing({ summary }: { summary: Summary }) {
  const { groups, recovered, lookups } = summary.missing
  const failedCargoTrees = groups.find(({ key }) => key === 'cargo')?.trees[1]
  return (
    <Section
      id="missing"
      layout="sidebar"
      className="missing-section"
      title="Missing data"
      copy={(
        <>
          <p className="section-copy">
            Without retries, {percent(share(recovered, lookups))} of lookups would wrongly look unscored. The plain API address returns 404 for repositories scored under their canonical GitHub name, and for some that answer only with a trailing slash (<a href="https://github.com/ossf/scorecard-webapp/issues/1087">ossf/scorecard-webapp#1087</a>). Retrying both recovered {count(recovered)} of {count(lookups)} lookups.
          </p>
          <p className="section-copy">
            Some scores are stale with no error. The API is case-sensitive, so a lowercased name can return a 2022 scan with status 200 and a retry that waits for a 404 never runs.
            Of 234 repositories with a scan older than six months, 99 have a newer result under their canonical GitHub name and 45 of those fall on the other side of {summary.cutoffs.low}. 68 more are not found by GitHub at lookup time but still return a score.
            Correcting them moves the median weak share from 65% to 64% in npm and from 53% to 52% in Cargo, and leaves PyPI at 17%.
          </p>
          <p className="section-copy">
            deps.dev stopped building dependency graphs on 14 December 2026 (<a href="https://github.com/google/deps.dev/issues/427">google/deps.dev#427</a>), so newer releases have none, and a lockfile recovered every affected default release in my sample.
            {failedCargoTrees !== undefined && (
              <> It also could not resolve 2,586 Cargo trees, 2,432 of them because it finds no candidates for one dependency version. I resolved 2,554 of those with cargo itself, which leaves {count(failedCargoTrees)}. Cargo's package sets match deps.dev exactly for 64 of 150 trees both can resolve, so the Cargo figures mix two sources.</>
            )}
          </p>
        </>
      )}
    >
      <figure className="section-figure missing-groups">
        {groups.map((group) => <MissingBreakdown key={group.key} group={group} />)}
      </figure>
    </Section>
  )
}
