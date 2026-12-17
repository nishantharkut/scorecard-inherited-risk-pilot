import { ChoiceRanges } from '../charts/ChoiceRanges'
import { CutoffChart } from '../charts/CutoffChart'
import { Section } from '../components/Section'
import { percent, studyEcosystems, type MissingTreatment, type Summary } from '../data'

const treatments: [key: MissingTreatment, label: string][] = [
  ['exclude', 'left out'], ['above', 'all fine'], ['below', 'all weak'],
]

function CutoffTable({ summary }: { summary: Summary }) {
  return (
    <div className="table-scroll" role="region" tabIndex={0} aria-label="Median weak share at different cutoffs">
      <table className="sensitivity-table" aria-label="Median weak share by ecosystem, weak cutoff and treatment of unscored repositories">
        <thead>
          <tr>
            <th rowSpan={2} scope="col">Weak cutoff</th>
            {studyEcosystems.map((eco) => <th className="eco-start" key={eco} scope="colgroup" colSpan={treatments.length}>{summary.ecosystems[eco]}</th>)}
          </tr>
          <tr>
            {studyEcosystems.flatMap((eco) => treatments.map(([key, label], index) => (
              <th className={index === 0 ? 'eco-start' : undefined} key={`${eco}-${key}`} scope="col">{label}</th>
            )))}
          </tr>
        </thead>
        <tbody>
          {summary.sensitivity.map(([cutoff, values]) => (
            <tr key={cutoff}>
              <th scope="row">Below {cutoff}</th>
              {studyEcosystems.flatMap((eco) => treatments.map(([key], index) => {
                const main = cutoff === summary.cutoffs.low && key === 'exclude'
                return (
                  <td key={`${eco}-${key}`} className={index === 0 ? 'eco-start' : undefined} data-main={main}>
                    {percent(values[eco][key])}{main && <span className="sr-only">, used throughout the page</span>}
                  </td>
                )
              }))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Cutoffs({ summary }: { summary: Summary }) {
  const { sensitivity, cutoffs, choices } = summary
  const levelRange = (eco: (typeof studyEcosystems)[number]) => {
    const values = sensitivity.map(([, cells]) => cells[eco].exclude).filter((value): value is number => value !== null)
    return `${percent(Math.min(...values)).slice(0, -1)} to ${percent(Math.max(...values))}`
  }
  const choiceRange = (eco: (typeof studyEcosystems)[number]) => {
    const values = choices[eco].filter(([, , projects]) => projects >= 10).map(([, , , median]) => median).filter((value): value is number => value !== null)
    return `${percent(Math.min(...values)).slice(0, -1)} to ${percent(Math.max(...values))}`
  }
  const sameOrder = sensitivity.every(([, cells]) => (['exclude', 'above', 'below'] as const).every((treatment) => {
    const { npm, cargo, pypi } = { npm: cells.npm[treatment], cargo: cells.cargo[treatment], pypi: cells.pypi[treatment] }
    return npm !== null && cargo !== null && pypi !== null && npm > cargo && cargo > pypi
  }))
  const lowest = sensitivity.reduce((first, row) => (row[0] < first[0] ? row : first))
  return (
    <Section
      id="cutoffs"
      layout="sidebar"
      title="Cutoffs"
      copy={(
        <>
          <p className="section-copy">
            The weak cutoff changes the level a lot: the median runs from {levelRange('npm')} in npm, {levelRange('pypi')} in PyPI and {levelRange('cargo')} in Cargo across cutoffs {sensitivity.map(([cutoff]) => cutoff).join(', ')}.
            {sameOrder ? ' The order does not change: npm is above Cargo and Cargo above PyPI in every case.' : ' The order of the ecosystems also changes between cases.'}{' '}
            The word "mostly" for npm needs a cutoff of {cutoffs.low} or more: at {lowest[0]} the median is {percent(lowest[1].npm.exclude)}, or {percent(lowest[1].npm.above)} if unscored repositories count as fine.
          </p>
          <p className="section-copy">
            The project's own cutoff and the minimum number of scored dependency repositories matter much less: {choiceRange('npm')} in npm, {choiceRange('pypi')} in PyPI and {choiceRange('cargo')} in Cargo.
          </p>
        </>
      )}
    >
      <figure className="section-figure cutoff-figure">
        <CutoffChart summary={summary} />
        <ChoiceRanges summary={summary} />
        <details className="cutoff-details">
          <summary>Show the numbers</summary>
          <CutoffTable summary={summary} />
        </details>
      </figure>
    </Section>
  )
}
