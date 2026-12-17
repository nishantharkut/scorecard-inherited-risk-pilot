import type { ReactNode } from 'react'

export function Section({ id, title, copy, aside, layout = 'split-header', reverse = false, children, className = '' }: {
  id: string
  title: string
  copy?: ReactNode
  aside?: ReactNode
  layout?: 'split-header' | 'sidebar'
  reverse?: boolean
  children: ReactNode
  className?: string
}) {
  return (
    <section
      id={id}
      aria-labelledby={`${id}-title`}
      className={`section section-${layout} ${reverse ? 'section-reverse' : ''} ${className}`.trim()}
    >
      {layout === 'sidebar' ? (
        <div className="section-intro">
          <h2 id={`${id}-title`}>{title}</h2>
          {copy}
        </div>
      ) : (
        <>
          <div className="section-heading">
            <h2 id={`${id}-title`}>{title}</h2>
            {copy}
          </div>
          {aside && <div className="section-aside">{aside}</div>}
        </>
      )}
      {children}
    </section>
  )
}
