import { percent, studyEcosystems, type Summary } from '../data'
import { Mark } from './Marks'
import { linear } from './scales'
import { useChartWidth } from './useChartWidth'

export function ChoiceRanges({ summary }: { summary: Summary }) {
  const { ref, width } = useChartWidth()
  const { choices, ecosystems } = summary
  const compact = width < 520
  const labelWidth = compact ? 56 : 72
  const top = 28
  const rowHeight = 40
  const height = top + studyEcosystems.length * rowHeight + 8
  const x = linear(1, labelWidth, width - 16)
  const ticks = compact ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1]

  const rows = studyEcosystems.map((eco, index) => {
    const cells = choices[eco].filter(([, , projects, median]) => projects >= 10 && median !== null)
    const values = cells.map(([, , , median]) => median as number)
    const base = choices[eco].find(([cut, minimum]) => cut === summary.cutoffs.well && minimum === summary.cutoffs.minimum_dependencies)
    return { eco, y: top + index * rowHeight + rowHeight / 2, min: Math.min(...values), max: Math.max(...values), base: base?.[3] ?? null }
  })
  const description = 'Median weak share across own-score cutoffs 6, 7 and 8 and minimums of 5, 10 and 20 scored dependency repositories. ' +
    rows.map((row) => `${ecosystems[row.eco]} ${percent(row.min)} to ${percent(row.max)}.`).join(' ')

  return (
    <div className="choice-ranges">
      <p className="chart-title">Median weak share across the other two choices</p>
      <div ref={ref} className="chart-frame">
        {width > 0 && (
          <svg role="img" aria-label={description} width={width} height={height}>
            {ticks.map((tick) => (
              <g key={tick}>
                <text className="chart-num" x={x(tick)} y={18} textAnchor="middle">{percent(tick)}</text>
                <line x1={x(tick)} x2={x(tick)} y1={top} y2={height} className={tick === 0.5 ? 'chart-axis' : 'chart-grid'} strokeDasharray={tick === 0.5 ? '4 4' : undefined} />
              </g>
            ))}
            {rows.map((row) => (
              <g key={row.eco}>
                <text className="check-label" x={0} y={row.y} dominantBaseline="middle">{ecosystems[row.eco]}</text>
                <line x1={x(row.min)} x2={x(row.max)} y1={row.y} y2={row.y} className={`range-line range-wide range-${row.eco}`} />
                {row.base !== null && <Mark eco={row.eco} x={x(row.base)} y={row.y} size={5} />}
                <text className="chart-num" x={x(row.max) + 10} y={row.y} dominantBaseline="middle">{percent(row.min).slice(0, -1)} to {percent(row.max)}</text>
              </g>
            ))}
          </svg>
        )}
      </div>
      <p className="chart-note">The bar runs from the lowest to the highest median over own-score cutoffs 6, 7 and 8 and minimums of 5, 10 and 20 scored dependency repositories, using combinations with at least 10 projects. The mark is the combination used on this page.</p>
    </div>
  )
}
