import { count, scoreText, type Repository } from '../data'
import { PlotTargets } from './PlotTargets'
import { linear, swarm } from './scales'
import { useChartWidth } from './useChartWidth'

export function ScoreStrip({ repositories, cutoff }: { repositories: Repository[]; cutoff: number }) {
  const { ref, width } = useChartWidth()
  const maxScore = 10
  const x = linear(maxScore, 14, width - 14)
  const scored = repositories.flatMap(([name, score]) => score === null ? [] : [{ name, score }])
  const points = swarm(scored.map(({ score }) => score), x, 11, 14)
  const topPad = 24
  const halfHeight = Math.max(32, ...points.map((point) => Math.abs(point.y) + 7))
  const height = topPad + 2 * halfHeight
  const centerY = topPad + halfHeight
  const ticks = Array.from({ length: maxScore + 1 }, (_, index) => index)
    .filter((tick) => width >= 400 || tick === cutoff || tick % 2 === 0)
  const description = `Dependency scores range from 0 to ${maxScore}. ${count(scored.length)} repositories have a score, ${count(scored.filter(({ score }) => score < cutoff).length)} score below ${cutoff}, and ${count(repositories.length - scored.length)} have no score.`

  return (
    <div ref={ref} className="chart-frame score-strip">
      {width > 0 && (
        <>
          <svg role="img" aria-label={description} width={width} height={height + 24}>
            <rect x={x(0)} y={0} width={x(cutoff) - x(0)} height={height} className="score-weak-band" />
            <text x={x(0) + 6} y={14} className="score-band-label weak-text">Below {cutoff}</text>
            <text x={x(cutoff) + 6} y={14} className="score-band-label sound-text">{cutoff} or more</text>
            {ticks.map((value) => (
              <g key={value}>
                <line x1={x(value)} x2={x(value)} y1={0} y2={height} className={value === cutoff ? 'median-line' : 'chart-grid'} />
                <text className="chart-num" x={x(value)} y={height + 18} textAnchor="middle">{value}</text>
              </g>
            ))}
            <line x1={x(0)} x2={x(maxScore)} y1={height} y2={height} className="chart-axis" />
            {points.map((point, index) => (
              <circle key={index} cx={point.x} cy={point.y + centerY} r={5} className={scored[index].score < cutoff ? 'score-dot fill-weak' : 'score-dot fill-sound'} />
            ))}
          </svg>
          <PlotTargets targets={points.map((point, index) => ({
            x: point.x,
            y: point.y + centerY,
            label: `${scored[index].name.replace(/^github\.com\//, '')}: ${scoreText(scored[index].score)}`,
          })).sort((first, second) => first.x - second.x || first.y - second.y)} />
        </>
      )}
    </div>
  )
}
