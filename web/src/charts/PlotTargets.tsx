import { useId, useRef, useState, type PointerEvent } from 'react'
import { Tooltip } from '../components/Tooltip'
import type { Point } from './scales'

export type Target = Point & { label: string; activate?: () => void }

export function PlotTargets({ targets }: { targets: Target[] }) {
  const buttons = useRef<(HTMLButtonElement | null)[]>([])
  const instructions = useId()
  const [tabbable, setTabbable] = useState(0)
  const [hovered, setHovered] = useState<number>()
  const [focused, setFocused] = useState<number>()
  const active = hovered ?? focused
  const anchor = active === undefined ? null : buttons.current[active]
  const target = active === undefined ? undefined : targets[active]
  const clickable = targets.some((point) => point.activate)

  function nearest(event: PointerEvent<HTMLDivElement>) {
    const bounds = event.currentTarget.getBoundingClientRect()
    const x = event.clientX - bounds.left
    const y = event.clientY - bounds.top
    let distance = event.pointerType === 'touch' ? 20 : 10
    let index: number | undefined

    targets.forEach((point, candidate) => {
      const delta = Math.hypot(x - point.x, y - point.y)
      if (delta <= distance) {
        index = candidate
        distance = delta
      }
    })
    return index
  }

  return (
    <div
      className="plot-targets"
      role="group"
      aria-label="Plot points"
      aria-describedby={instructions}
      data-clickable={clickable && hovered !== undefined}
      onPointerMove={(event) => {
        if (event.pointerType !== 'touch') setHovered(nearest(event))
      }}
      onPointerLeave={() => setHovered(undefined)}
      onPointerCancel={() => setHovered(undefined)}
      onPointerUp={(event) => {
        if (event.button !== 0) return
        const index = nearest(event)
        if (index === undefined) return
        const point = targets[index]
        if (point.activate) point.activate()
        else if (event.pointerType === 'touch') setHovered(hovered === index ? undefined : index)
      }}
    >
      <span id={instructions} className="sr-only">Use the arrow keys to move between points.</span>
      {targets.map((point, index) => (
        <button
          className="plot-target"
          key={index}
          type="button"
          ref={(element) => { buttons.current[index] = element }}
          aria-label={point.label}
          tabIndex={index === tabbable ? 0 : -1}
          data-active={active === index}
          style={{ left: point.x, top: point.y }}
          onFocus={() => {
            setHovered(undefined)
            setFocused(index)
            setTabbable(index)
          }}
          onBlur={() => setFocused(undefined)}
          onClick={point.activate}
          onKeyDown={(event) => {
            if (event.key === 'Escape') { setHovered(undefined); setFocused(undefined) }
            if (['ArrowLeft', 'ArrowUp', 'ArrowRight', 'ArrowDown', 'Home', 'End'].includes(event.key)) {
              event.preventDefault()
              const last = targets.length - 1
              const direction = event.key === 'ArrowLeft' || event.key === 'ArrowUp' ? -1 : 1
              const next = event.key === 'Home' ? 0 : event.key === 'End' ? last : Math.max(0, Math.min(index + direction, last))
              buttons.current[next]?.focus()
            }
            if (!point.activate && (event.key === 'Enter' || event.key === ' ')) setFocused(index)
          }}
        />
      ))}
      {anchor && target && <Tooltip anchor={anchor} text={target.label} />}
    </div>
  )
}
