import type { StudyEcosystem } from '../data'
import type { Point } from './scales'

export function Mark({ eco, x, y, size = 5 }: Point & { eco: StudyEcosystem; size?: number }) {
  switch (eco) {
    case 'npm':
      return <circle cx={x} cy={y} r={size} className="mark mark-npm" />
    case 'pypi':
      return <rect x={x - size} y={y - size} width={2 * size} height={2 * size} rx={0.7} className="mark mark-pypi" />
    case 'cargo':
      return <polygon points={`${x},${y - size - 1} ${x - size - 1},${y + size} ${x + size + 1},${y + size}`} className="mark mark-cargo" />
  }
}

export function MarkKey({ eco, label }: { eco: StudyEcosystem; label: string }) {
  return (
    <span className="mark-key">
      <svg aria-hidden="true" width="16" height="16"><Mark eco={eco} x={8} y={8} /></svg>
      {label}
    </span>
  )
}
