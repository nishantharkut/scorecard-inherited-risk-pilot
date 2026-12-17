import { useEffect, useState } from 'react'

const links = [
  ['answer', 'Answer'], ['lookup', 'Look up'], ['checks', 'Checks'], ['shared', 'Shared'],
  ['onefix', 'One-check fixes'], ['depth', 'Depth'], ['vulnerable', 'Vulnerabilities'],
  ['missing', 'Missing data'], ['cutoffs', 'Cutoffs'], ['method', 'Method'],
] as const

export function Header() {
  const [scrolled, setScrolled] = useState(false)
  const [current, setCurrent] = useState('answer')

  useEffect(() => {
    function update() {
      setScrolled(window.scrollY > 0)
      let active: string = links[0][0]
      const header = document.getElementById('site-header')
      const top = (header?.offsetHeight ?? 0) + 180
      for (const [id] of links) {
        const section = document.getElementById(id)
        if (section && section.getBoundingClientRect().top <= top) active = id
      }
      if (window.scrollY > 0 && window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2) {
        active = 'method'
      }
      setCurrent(active)
    }

    update()
    window.addEventListener('scroll', update, { passive: true })
    window.addEventListener('resize', update)
    return () => {
      window.removeEventListener('scroll', update)
      window.removeEventListener('resize', update)
    }
  }, [])

  return (
    <header id="site-header" className="site-header" data-scrolled={scrolled}>
      <div className="container header-inner">
        <a className="brand" href="#answer">Inherited Scorecard risk</a>
        <nav className="site-nav" aria-label="Sections">
          {links.map(([id, label]) => (
            <a key={id} href={`#${id}`} aria-current={current === id ? 'location' : undefined}>{label}</a>
          ))}
        </nav>
      </div>
    </header>
  )
}
