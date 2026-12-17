import { useId, useRef, useState, type KeyboardEvent } from 'react'
import type { PackageRoot } from '../data'

const collator = new Intl.Collator('en', { sensitivity: 'base' })

export function sortPackages(roots: PackageRoot[]) {
  return [...roots].sort(([name, version], [otherName, otherVersion]) =>
    collator.compare(name, otherName) || collator.compare(version, otherVersion),
  )
}

function findMatches(roots: PackageRoot[], query: string) {
  const term = query.trim().toLowerCase()
  if (!term) return []

  const exact: PackageRoot[] = []
  const prefix: PackageRoot[] = []
  const substring: PackageRoot[] = []
  for (const root of roots) {
    const name = root[0].toLowerCase()
    if (name === term) exact.push(root)
    else if (name.startsWith(term)) prefix.push(root)
    else if (name.includes(term)) substring.push(root)
  }

  return [...exact, ...prefix, ...substring].slice(0, 10)
}

export function PackageSearch({ roots, query, label, onChange, onSelect }: {
  roots: PackageRoot[]
  query: string
  label: string
  onChange: (query: string) => void
  onSelect: (root: PackageRoot) => void
}) {
  const id = useId()
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const listRef = useRef<HTMLUListElement>(null)
  const matches = findMatches(roots, query)
  const expanded = open && matches.length > 0

  function close() {
    setOpen(false)
    setActive(-1)
  }

  function choose(root: PackageRoot) {
    close()
    onSelect(root)
  }

  function handleKey(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Escape') {
      close()
      return
    }

    if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && matches.length) {
      event.preventDefault()
      const next = event.key === 'ArrowDown'
        ? (!expanded || active < 0 ? 0 : Math.min(active + 1, matches.length - 1))
        : (!expanded || active < 0 ? matches.length - 1 : Math.max(active - 1, 0))
      setOpen(true)
      setActive(next)
      listRef.current?.children[next]?.scrollIntoView({ block: 'nearest' })
    }

    if (event.key === 'Enter' && expanded) {
      event.preventDefault()
      choose(matches[Math.max(0, active)])
    }
  }

  return (
    <div className="package-search">
      <label htmlFor={id}>Package name</label>
      <div className="search-field">
        <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.7">
          <circle cx="10.5" cy="10.5" r="5.75" />
          <path d="m15 15 4.5 4.5" />
        </svg>
        <input
          id={id}
          type="text"
          role="combobox"
          autoComplete="off"
          spellCheck={false}
          aria-label={`${label} package name`}
          aria-autocomplete="list"
          aria-expanded={expanded}
          aria-controls={expanded ? `${id}-matches` : undefined}
          aria-activedescendant={expanded && active >= 0 ? `${id}-option-${active}` : undefined}
          value={query}
          placeholder={`Search ${label} packages`}
          onChange={(event) => {
            onChange(event.target.value)
            setActive(-1)
            setOpen(true)
          }}
          onClick={() => setOpen(true)}
          onBlur={close}
          onKeyDown={handleKey}
        />
      </div>
      {expanded && (
        <ul ref={listRef} id={`${id}-matches`} className="search-matches" role="listbox" aria-label="Matching packages">
          {matches.map((root, index) => (
            <li
              key={`${root[0]}@${root[1]}`}
              id={`${id}-option-${index}`}
              role="option"
              aria-selected={index === active}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => choose(root)}
            >
              <span>{root[0]}</span><span className="match-version">{root[1]}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
