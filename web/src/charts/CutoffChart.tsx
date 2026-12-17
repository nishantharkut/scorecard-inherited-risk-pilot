import { percent, studyEcosystems, type Summary } from '../data'
import { Mark, MarkKey } from './Marks'
import { linear } from './scales'
import { useChartWidth } from './useChartWidth'

const lanes = { npm: -16, pypi: 0, cargo: 16 } as const
const treatments = ['exclude', 'above', 'below'] as const

export function CutoffChart({ summary }: { summary: Summary }) {
  const { ref, width } = useChartWidth()
  const { sensitivity, ecosystems, cutoffs } = summary
  const compact = width < 520
  const left = 44
  const right = compact ? 56 : 108
  const top = 28
  const height = 300
  const bottom = height - 44
  const y = linear(1, bottom, top)
  const columnWidth = (width - left - right) / sensitivity.length
  const columnX = (index: number) => left + columnWidth * (index + 0.5)
  const used = sensitivity.findIndex(([cutoff]) => cutoff === cutoffs.low)
  const ticks = [0, 0.25, 0.5, 0.75, 1]

  const labelY = (() => {
    const entries = studyEcosystems
      .map((eco) => ({ eco, y: y(sensitivity.at(-1)?.[1][eco].exclude ?? 0) }))
      .sort((first, second) => first.y - second.y)
    for (let index = 1; index < entries.length; index += 1) {
      entries[index].y = Math.max(entries[index].y, entries[index - 1].y + 16)
    }
    return Object.fromEntries(entries.map((entry) => [entry.eco, entry.y])) as Record<(typeof studyEcosystems)[number], number>
  })()

  const description = 'Median weak share by weak cutoff. ' + sensitivity.map(([cutoff, cells]) =>
    `Below ${cutoff}: ${studyEcosystems.map((eco) => `${ecosystems[eco]} ${percent(cells[eco].exclude)}`).join(', ')}.`,
  ).join(' ')

  return (
    <div className="cutoff-chart">
      <div className="check-legend">
        <p className="chart-title">Median weak share by weak cutoff</p>
        <div className="legend">
          {studyEcosystems.map((eco) => <MarkKey key={eco} eco={eco} label={ecosystems[eco]} />)}
        </div>
      </div>
      <div ref={ref} className="chart-frame">
        {width > 0 && (
          <svg role="img" aria-label={description} width={width} height={height}>
            {used >= 0 && (
              <>
                <rect x={columnX(used) - columnWidth / 2} y={top - 8} width={columnWidth} height={bottom - top + 8} className="used-band" />
                <text className="chart-num" x={columnX(used)} y={top - 14} textAnchor="middle">used on this page</text>
              </>
            )}
            {ticks.map((tick) => (
              <g key={tick}>
                <line x1={left} x2={width - right + 8} y1={y(tick)} y2={y(tick)} className={tick === 0.5 ? 'chart-axis' : 'chart-grid'} strokeDasharray={tick === 0.5 ? '4 4' : undefined} />
                <text className="chart-num" x={left - 8} y={y(tick)} textAnchor="end" dominantBaseline="middle">{percent(tick)}</text>
              </g>
            ))}
            {sensitivity.map(([cutoff], index) => (
              <text key={cutoff} className="chart-num" x={columnX(index)} y={bottom + 24} textAnchor="middle">Below {cutoff}</text>
            ))}
            {studyEcosystems.map((eco) => {
              const points = sensitivity.map(([, cells], index) => ({ index, ...cells[eco] }))
              const path = points.map((point, order) => `${order ? 'L' : 'M'}${columnX(point.index) + lanes[eco]},${y(point.exclude ?? 0)}`).join('')
              return (
                <g key={eco}>
                  <path d={path} className={`cutoff-line cutoff-line-${eco}`} />
                  {points.map((point) => {
                    const values = treatments.map((key) => point[key]).filter((value): value is number => value !== null)
                    const x = columnX(point.index) + lanes[eco]
                    return (
                      <g key={point.index}>
                        <line x1={x} x2={x} y1={y(Math.min(...values))} y2={y(Math.max(...values))} className={`range-line range-${eco}`} />
                        <Mark eco={eco} x={x} y={y(point.exclude ?? 0)} size={5} />
                      </g>
                    )
                  })}
                  {!compact && points.at(-1) && (
                    <text className="check-label" x={columnX(points.at(-1)!.index) + lanes[eco] + 22} y={labelY[eco]} dominantBaseline="middle">
                      {ecosystems[eco]} {percent(points.at(-1)!.exclude)}
                    </text>
                  )}
                </g>
              )
            })}
          </svg>
        )}
      </div>
      <p className="chart-note">Each mark is the median with unscored repositories left out. The thin bar behind it runs from the lowest to the highest median when unscored repositories count as fine or as weak.</p>
    </div>
  )
}
