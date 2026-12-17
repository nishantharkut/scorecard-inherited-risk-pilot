import { StackedBar } from '../charts/StackedBar'
import { MarkKey } from '../charts/Marks'
import { Section } from '../components/Section'
import { percent, share, studyEcosystems, type Summary } from '../data'

export function Depth({ summary }: { summary: Summary }) {
  const { depth, ecosystems, cutoffs } = summary
  const rate = ([total, low]: [number, number]) => percent(share(low, total))

  return (
    <Section
      id="depth"
      layout="sidebar"
      title="Depth"
      copy={(
        <p className="section-copy">
          For projects with five or more weak dependency repositories, the median share reached only through indirect dependencies is {percent(depth.npm.indirect_only_median)} in npm, {percent(depth.pypi.indirect_only_median)} in PyPI and {percent(depth.cargo.indirect_only_median)} in Cargo.
          Indirect repositories are about as often weak as direct ones in npm and Cargo and less often in PyPI, so stopping at direct dependencies would miss most of them.
        </p>
      )}
    >
      <figure className="section-figure depth-figure">
        <div className="depth-header" aria-hidden="true">
          <div />
          <div className="depth-bar-labels">
            <span>Reached directly</span>
            <span>Only through indirect dependencies</span>
          </div>
          <div />
        </div>
        {studyEcosystems.map((eco) => {
          const row = depth[eco]
          const onlyIndirect = row.indirect_only_median
          const directRate = rate(row.direct)
          const indirectRate = rate(row.indirect)
          const parts = onlyIndirect === null ? null : [
            { value: 1 - onlyIndirect, className: 'fill-sound' },
            { value: onlyIndirect, className: 'fill-sound-soft' },
          ]
          return (
            <div key={eco} className="depth-row">
              <MarkKey eco={eco} label={ecosystems[eco]} />
              {parts === null
                ? <p className="legend">Median indirect share n/a</p>
                : <StackedBar parts={parts} showValues description={`${ecosystems[eco]}: ${percent(parts[0].value)} reached directly and ${percent(parts[1].value)} only through indirect dependencies.`} />}
              <dl className="depth-rates">
                <div><dt>Direct below {cutoffs.low}</dt><dd>{directRate}</dd></div>
                <div><dt>Indirect below {cutoffs.low}</dt><dd>{indirectRate}</dd></div>
              </dl>
            </div>
          )
        })}
      </figure>
    </Section>
  )
}
