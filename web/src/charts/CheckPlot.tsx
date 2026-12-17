import { count, percent, share, studyEcosystems, type FailingCheck, type Summary } from '../data'
import { Mark, MarkKey } from './Marks'
import { PlotTargets } from './PlotTargets'
import { linear } from './scales'
import { useChartWidth } from './useChartWidth'

export function CheckPlot({ checks, ecosystems, cutoff }: {
  checks: FailingCheck[]
  ecosystems: Summary['ecosystems']
  cutoff: number
}) {
  const { ref, width } = useChartWidth()
  const compact = width < 550
  const labelWidth = compact ? 152 : 176
  const rowHeight = 36
  const top = 24
  const height = top + checks.length * rowHeight
  const x = linear(1, labelWidth, width - 16)
  const ticks = compact ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1]
  const marks = checks.flatMap(([check, results], row) =>
    studyEcosystems.map((eco, lane) => {
      const [low, total] = results[eco]
      const rate = share(low, total)
      return {
        eco, check, rate, x: x(rate), y: top + row * rowHeight + rowHeight / 2 + (lane - 1) * 8,
        label: `${ecosystems[eco]}: ${count(low)} of ${count(total)} scored repositories below ${cutoff} (${percent(rate)})`,
      }
    }),
  )
  const description = `Share of scored repositories below ${cutoff} on each check. ` + checks.map(([check, results]) =>
    `${check}: ${studyEcosystems.map((eco) => {
      const [low, total] = results[eco]
      return `${ecosystems[eco]} ${percent(share(low, total))}`
    }).join(', ')}.`,
  ).join(' ')

  return (
    <div className="check-plot">
      <div className="check-legend">
        <p className="chart-title">Scored repositories below {cutoff} on each check</p>
        <div className="legend">
          {studyEcosystems.map((eco) => <MarkKey key={eco} eco={eco} label={ecosystems[eco]} />)}
        </div>
      </div>
      <div ref={ref} className="chart-frame">
        {width > 0 && (
          <>
            <svg role="img" aria-label={description} width={width} height={height}>
              {ticks.map((tick) => (
                <g key={tick}>
                  <text className="chart-num" x={x(tick)} y={18} textAnchor="middle">{percent(tick)}</text>
                  <line x1={x(tick)} x2={x(tick)} y1={top} y2={height} className="chart-grid" />
                </g>
              ))}
              {checks.map(([check], index) => {
                const y = top + index * rowHeight
                return (
                  <g key={check}>
                    <line x1={0} x2={width} y1={y} y2={y} className="chart-grid" />
                    <text className="check-label" x={0} y={y + rowHeight / 2} dominantBaseline="middle">{check}</text>
                  </g>
                )
              })}
              {marks.map((mark) => <Mark key={`${mark.check}-${mark.eco}`} {...mark} size={4.5} />)}
            </svg>
            <PlotTargets targets={marks} />
          </>
        )}
      </div>
    </div>
  )
}
