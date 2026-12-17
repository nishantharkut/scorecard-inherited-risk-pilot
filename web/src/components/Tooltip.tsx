import { useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'

export function Tooltip({ anchor, text }: { anchor: HTMLElement; text: string }) {
  const ref = useRef<HTMLDivElement>(null)
  const [position, setPosition] = useState<{ left: number; top: number }>()

  useLayoutEffect(() => {
    function place() {
      if (!ref.current) return
      const tip = ref.current.getBoundingClientRect()
      const point = anchor.getBoundingClientRect()
      const center = point.left + point.width / 2
      setPosition({
        left: Math.max(8, Math.min(center - tip.width / 2, window.innerWidth - tip.width - 8)),
        top: point.top - tip.height - 4 > 8 ? point.top - tip.height - 4 : point.bottom + 4,
      })
    }

    place()
    window.addEventListener('scroll', place, true)
    window.addEventListener('resize', place)
    return () => {
      window.removeEventListener('scroll', place, true)
      window.removeEventListener('resize', place)
    }
  }, [anchor, text])

  return createPortal(
    <div ref={ref} role="tooltip" className="tooltip" style={position ?? { visibility: 'hidden' }}>
      {text}
    </div>,
    document.body,
  )
}
