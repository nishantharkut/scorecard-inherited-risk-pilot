import { count, percent, share, type OneCheckFix } from '../data'
import { linear } from './scales'
import { useChartWidth } from './useChartWidth'

const step = 0.1
const fixBarLimit = 6

function eligibleLabel(lifted: number, eligible: number) {
  return `${count(lifted)} of ${count(eligible)} eligible`
}

export function FixBars({ data, label, maximum }: { data: OneCheckFix; label: string; maximum: number }) {
  const { ref, width } = useChartWidth()
  const results = data.by_check.slice(0, fixBarLimit)
  const compact = width < 440
  const start = compact ? 0 : 140
  const end = width - (compact ? 16 : 160)
  const span = end - start
  const ticks = span < 66 ? [0, maximum] : span < 110 ? [0, maximum / 2, maximum]
    : Array.from({ length: Math.round(maximum / step) + 1 }, (_, index) => index * step)
  const x = linear(maximum, start, end)
  const rowHeight = compact ? 52 : 36
  const top = 8
  const bottom = top + results.length * rowHeight
  const description = `${label}: bars show the share of all ${count(data.reproduced)} weak repositories that each check could lift to the cutoff. ` + results.map(([check, lifted, eligible]) =>
    `${check}, ${eligibleLabel(lifted, eligible)} (${percent(share(lifted, data.reproduced))} of all weak repositories).`,
  ).join(' ')

  return (
    <div ref={ref} className="chart-frame fix-bars">
      {width > 0 && (
        <svg role="img" aria-label={description} width={width} height={bottom + 24}>
          {compact && <line x1={start} x2={end} y1={bottom} y2={bottom} className="chart-axis" />}
          {ticks.map((tick) => (
            <g key={tick}>
              <line x1={x(tick)} x2={x(tick)} y1={compact ? bottom - 5 : top} y2={bottom} className={compact || tick === 0 ? 'chart-axis' : 'chart-grid'} />
              <text className="chart-num" x={x(tick)} y={bottom + 18} textAnchor={compact && tick === 0 ? 'start' : 'middle'}>{percent(tick)}</text>
            </g>
          ))}
          {results.map(([check, lifted, eligible], index) => {
            const y = top + (index + 0.5) * rowHeight
            const rate = share(lifted, data.reproduced)
            return (
              <g key={check}>
                <text className="fix-label" x={0} y={compact ? y - 11 : y} dominantBaseline="middle">{check}</text>
                <rect x={start} y={compact ? y + 4 : y - 7} width={x(rate) - start} height={14} rx={2} className="fill-sound" />
                <text className="chart-num" x={compact ? width : x(rate) + 7} y={compact ? y - 11 : y} textAnchor={compact ? 'end' : 'start'} dominantBaseline="middle">
                  {eligibleLabel(lifted, eligible)}
                </text>
              </g>
            )
          })}
        </svg>
      )}
    </div>
  )
}
