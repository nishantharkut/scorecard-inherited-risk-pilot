import { useId } from 'react'
import { percent } from '../data'
import { useChartWidth } from './useChartWidth'

export type BarPart = { value: number; className: string; label?: string }

export function StackedBar({ parts, description, showValues = false }: {
  parts: BarPart[]
  description: string
  showValues?: boolean
}) {
  const { ref, width } = useChartWidth()
  const clip = useId()
  const height = showValues ? 24 : 14
  let end = 0

  return (
    <div ref={ref} className="chart-frame stacked-bar">
      {width > 0 && (
        <svg role="img" aria-label={description} width={width} height={height}>
          <defs><clipPath id={clip}><rect width={width} height={height} rx={4} /></clipPath></defs>
          <g clipPath={`url(#${clip})`}>
            {parts.map(({ value, className, label }, index) => {
              const x = end
              const size = width * value
              end += size
              return (
                <g key={label ?? index}>
                  <rect x={x} y={0} width={size} height={height} className={`${className} stack-part`} />
                  {index > 0 && size > 0 && <line x1={x} x2={x} y1={0} y2={height} className="stack-divider" />}
                  {showValues && size >= 38 && (
                    <text className={`stack-text chart-num ${index > 0 ? 'stack-text-dark' : ''}`} x={x + size / 2} y={height / 2} dominantBaseline="middle" textAnchor="middle">{percent(value)}</text>
                  )}
                </g>
              )
            })}
          </g>
        </svg>
      )}
    </div>
  )
}
