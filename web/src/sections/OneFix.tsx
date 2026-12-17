import { FixBars } from '../charts/FixBars'
import { Section } from '../components/Section'
import { count, percent, share, studyEcosystems, type OneCheckFix, type Summary } from '../data'

const ofWeak = ({ lifted_any, weak }: OneCheckFix) => `${percent(share(lifted_any, weak))}`

export function OneFix({ summary }: { summary: Summary }) {
  const data = summary.one_check_fix
  const reproduced = studyEcosystems.reduce((sum, eco) => sum + data[eco].reproduced, 0)
  const highest = Math.max(...studyEcosystems.flatMap((eco) =>
    data[eco].by_check.map(([, n]) => share(n, data[eco].reproduced)),
  ))
  const maximum = Math.max(0.1, Math.ceil(highest * 10) / 10)

  const pooledLifted = studyEcosystems.reduce((sum, eco) => sum + data[eco].lifted_any, 0)
  const pooledWeak = studyEcosystems.reduce((sum, eco) => sum + data[eco].weak, 0)

  return (
    <Section
      id="onefix"
      title="One-check fixes"
      copy={(
        <p className="section-copy">
          Raising one check at a time to 10 would lift {count(pooledLifted)} of {count(pooledWeak)} weak dependency repositories ({percent(share(pooledLifted, pooledWeak))}) to {summary.cutoffs.low} or more: {ofWeak(data.npm)} in npm, {ofWeak(data.pypi)} in PyPI and {ofWeak(data.cargo)} in Cargo.
          I rebuilt each score from its checks with Scorecard's risk weights, which match the published score for all {count(reproduced)} of them. This is a calculation from published scores, not a test of real fixes.
        </p>
      )}
      aside={(
        <p className="section-copy">
          Eligible means the check ran and scored below 10. With the unrounded score instead of the published one-decimal score, {count(data.npm.lifted_any_unrounded)}, {count(data.pypi.lifted_any_unrounded)} and {count(data.cargo.lifted_any_unrounded)} would reach {summary.cutoffs.low}.
          Branch-Protection did not run for {count(data.npm.branch_protection_did_not_run)}, {count(data.pypi.branch_protection_did_not_run)} and {count(data.cargo.branch_protection_did_not_run)} of them, so its bar covers only the rest.
        </p>
      )}
    >
      <figure className="section-figure">
        <div className="multiples">
          {studyEcosystems.map((eco) => (
            <div key={eco} className="multiple">
              <div className="multiple-head">
                <h3>{summary.ecosystems[eco]}</h3>
                <span className="multiple-stat">{percent(share(data[eco].lifted_any, data[eco].weak))}</span>
              </div>
              <FixBars data={data[eco]} label={summary.ecosystems[eco]} maximum={maximum} />
            </div>
          ))}
        </div>
        <figcaption>Each bar is the share of all weak repositories that one check would lift.</figcaption>
      </figure>
    </Section>
  )
}
