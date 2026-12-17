import { count, percent, share, studyEcosystems, type Summary } from '../data'
import { MarkKey } from '../charts/Marks'
import { Section } from '../components/Section'

function ratioText(ratio: number | null, interval: [number, number] | null) {
  if (ratio === null || interval === null) return 'n/a'
  return `${ratio.toFixed(2)} (${interval[0].toFixed(2)} to ${interval[1].toFixed(2)})`
}

export function Vulnerable({ summary }: { summary: Summary }) {
  const { vulnerable, ecosystems, cutoffs } = summary
  const peak = Math.max(0.1, ...studyEcosystems.flatMap((eco) => [
    share(vulnerable[eco].low[1], vulnerable[eco].low[0]),
    share(vulnerable[eco].high[1], vulnerable[eco].high[0]),
  ]))
  return (
    <Section
      id="vulnerable"
      layout="sidebar"
      reverse
      title="Vulnerabilities"
      copy={(
        <p className="section-copy">
          Dependency versions under weak repositories do not have more OSV advisories. The rate is lower in npm and PyPI and shows no difference in Cargo.
          Intervals resample whole repositories, because versions of one repository share its score, and nothing is adjusted for package age or popularity.
        </p>
      )}
    >
      <figure className="section-figure vulnerable-figure">
        {studyEcosystems.map((eco) => {
          const row = vulnerable[eco]
          const [lowVersions, lowAdvisory] = row.low
          const [highVersions, highAdvisory] = row.high
          const [wellRoots, wellAffected] = row.well_roots
          return (
            <div className="vulnerable-row" key={eco}>
              <MarkKey eco={eco} label={ecosystems[eco]} />
              <div className="vulnerable-bars" role="img" aria-label={`${ecosystems[eco]}: ${percent(share(lowAdvisory, lowVersions))} of dependency versions under repositories below ${cutoffs.low} have an advisory, against ${percent(share(highAdvisory, highVersions))} under repositories at ${cutoffs.low} or more.`}>
                {([['Below ' + cutoffs.low, lowAdvisory, lowVersions, 'fill-weak'], [cutoffs.low + ' or more', highAdvisory, highVersions, 'fill-sound']] as const).map(([label, affected, total, fill]) => (
                  <div className="vulnerable-bar" key={label}>
                    <span className="vulnerable-bar-label">{label}</span>
                    <span className="vulnerable-track"><span className={`vulnerable-fill ${fill}`} style={{ width: `${100 * share(affected, total) / peak}%` }} /></span>
                    <span className="vulnerable-bar-value">{percent(share(affected, total))} <small>{count(affected)} of {count(total)}</small></span>
                  </div>
                ))}
              </div>
              <dl className="vulnerable-facts">
                <div><dt>Odds ratio, low vs higher</dt><dd>{ratioText(row.odds_ratio, row.odds_interval)}</dd></div>
                <div><dt>Projects scoring {cutoffs.well}+ that depend on an affected version</dt><dd>{percent(share(wellAffected, wellRoots))} <small>{count(wellAffected)} of {count(wellRoots)}</small></dd></div>
              </dl>
            </div>
          )
        })}
        <figcaption>Share of dependency package versions with at least one OSV advisory. Advisories are for the exact version, not a measure of whether the code is reachable. Project figures use projects with OSV results for at least 10 distinct dependency versions.</figcaption>
      </figure>
    </Section>
  )
}
