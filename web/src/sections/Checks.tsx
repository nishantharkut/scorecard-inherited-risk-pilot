import { joinWords, type Summary } from '../data'
import { CheckPlot } from '../charts/CheckPlot'
import { Section } from '../components/Section'

export function Checks({ summary }: { summary: Summary }) {
  const worst = summary.checks_failing.slice(0, 3).map(([name]) => name)
  return (
    <Section
      id="checks"
      layout="sidebar"
      reverse
      title="Checks"
      copy={(
        <p className="section-copy">
          {joinWords(worst)} score below {summary.cutoffs.low} in almost every dependency repository, so they cannot tell projects apart.
          Branch-Protection is left out because its −1 results are mostly inconclusive, often a protected branch the public scan cannot read (<a href="https://github.com/ossf/wg-bear/issues/106">wg-bear #106</a>).
        </p>
      )}
    >
      <figure className="section-figure">
        <CheckPlot checks={summary.checks_failing} ecosystems={summary.ecosystems} cutoff={summary.cutoffs.low} />
      </figure>
    </Section>
  )
}
