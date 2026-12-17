import { count, percent, scoreText, type HiddenRisk, type StudyEcosystem } from '../data'
import { Mark } from './Marks'
import { PlotTargets } from './PlotTargets'
import { linear, swarm } from './scales'
import { useChartWidth } from './useChartWidth'

const inset = 20
const ticks = [0, 0.25, 0.5, 0.75, 1]

export function Swarm({ eco, data, cutoff, showRest, markWeak, select }: {
  eco: StudyEcosystem
  data: HiddenRisk
  cutoff: number
  showRest: boolean
  markWeak: boolean
  select: (project: number) => void
}) {
  const { ref, width } = useChartWidth()
  const { label, well, rest } = data
  const { names = [], scores = [], counts = [], projects = [] } = well
  const [median, low, high] = well.median
  const x = linear(1, inset, width - inset)
  const main = swarm(well.values, x, width < 400 ? 8 : 9)
  const halfHeight = Math.max(32, ...main.map((point) => Math.abs(point.y) + 9))
  const plotHeight = halfHeight * 2
  const background = showRest ? swarm(rest.values, x, 4, Math.floor((halfHeight - 5) / 2) - 1) : []
  const targets = main.map((point, index) => ({
    x: point.x,
    y: point.y + halfHeight,
    label: `${names[index]}, own score ${scoreText(scores[index])}: ${percent(well.values[index])} of ${count(counts[index])} scored dependency repositories below ${cutoff}`,
    activate: () => select(projects[index]),
  })).sort((first, second) => first.x - second.x || first.y - second.y)
  const interval = low === null || high === null ? 'n/a' : `${percent(low)} to ${percent(high)}`
  const description = `${label} has ${count(well.values.length)} well scored projects. Median weak share: ${percent(median)}. 95% interval: ${interval}.${showRest ? ` The strip also shows ${count(rest.values.length)} projects below the well scored cutoff.` : ''}`

  return (
    <div ref={ref} className="chart-frame swarm-frame">
      {width > 0 && (
        <>
          <svg role="img" aria-label={description} width={width} height={plotHeight + 24}>
            {low !== null && high !== null && (
              <rect x={x(low)} y={3} width={Math.max(1, x(high) - x(low))} height={plotHeight - 3} className="interval-band" />
            )}
            {ticks.map((tick) => (
              <g key={tick}>
                <line x1={x(tick)} x2={x(tick)} y1={3} y2={plotHeight} className="chart-grid" />
                <text
                  className="chart-num"
                  x={x(tick)} y={plotHeight + 20}
                  textAnchor={tick === 0 ? 'start' : tick === 1 ? 'end' : 'middle'}
                >{percent(tick)}</text>
              </g>
            ))}
            <line x1={x(0) - 12} x2={x(1) + 12} y1={plotHeight} y2={plotHeight} className="chart-axis" />
            <line x1={x(0) - 12} x2={x(0) - 12} y1={3} y2={plotHeight} className="chart-grid" />
            <line x1={x(1) + 12} x2={x(1) + 12} y1={3} y2={plotHeight} className="chart-grid" />
            {background.map((point, index) => (
              <circle
                key={index} cx={point.x} cy={halfHeight + point.y} r={2}
                className={markWeak && rest.values[index] >= 0.5 ? 'ghost-dot ghost-dot-weak' : 'ghost-dot'}
              />
            ))}
            {median !== null && <line x1={x(median)} x2={x(median)} y1={3} y2={plotHeight} className="median-line" />}
            <g>
              {main.map((point, index) => (
                <g key={index} className={markWeak && well.values[index] >= 0.5 ? 'mark-weak' : ''}>
                  <Mark eco={eco} x={point.x} y={point.y + halfHeight} size={width < 400 ? 3.4 : 4.1} />
                </g>
              ))}
            </g>
          </svg>
          <PlotTargets targets={targets} />
        </>
      )}
    </div>
  )
}
