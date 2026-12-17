import { useEffect, useMemo, useState } from 'react'
import { LookupResult } from '../components/LookupResult'
import { PackageSearch, sortPackages } from '../components/PackageSearch'
import { Section } from '../components/Section'
import { SegmentedControl } from '../components/SegmentedControl'
import { loadLookup, type Ecosystem, type Lookup as LookupData, type PackageRoot, type Summary } from '../data'

export type LookupSelection = { ecosystem: Ecosystem; project: number }
type LoadResult = { file: string; data: LookupData } | { file: string; error: string }
type Search =
  | { kind: 'query'; text: string }
  | { kind: 'named'; text: string }
  | { kind: 'package'; root: PackageRoot }
  | { kind: 'project'; index: number }
const noRoots: PackageRoot[] = []

export function Lookup({ summary, selection }: { summary: Summary; selection?: LookupSelection }) {
  const { order, ecosystems } = summary.lookup
  const [ecosystem, setEcosystem] = useState(selection?.ecosystem ?? order[0])
  const [search, setSearch] = useState<Search>(selection
    ? { kind: 'project', index: selection.project }
    : { kind: 'query', text: '' })
  const [result, setResult] = useState<LoadResult>()
  const [attempt, setAttempt] = useState(0)
  const { file, label, examples } = ecosystems[ecosystem]
  const query = search.kind === 'package' ? search.root[0] : search.kind === 'project' ? '' : search.text
  const term = query.trim().toLowerCase()
  const requested = search.kind === 'project' || term ? file : undefined
  const current = result?.file === requested ? result : undefined
  const data = current && 'data' in current ? current.data : undefined
  const error = current && 'error' in current ? current.error : undefined
  const roots = useMemo(() => data ? sortPackages(data.packages) : noRoots, [data])
  const project = search.kind === 'project' ? data?.projects[search.index] : undefined
  const selectedPackage = search.kind === 'package' ? search.root
    : search.kind === 'named' ? roots.find(([name]) => name.toLowerCase() === term) : undefined
  const hasMatch = term && roots.some(([name]) => name.toLowerCase().includes(term))
  const shortLabel = label.replace(/ \(.+\)$/, '')

  useEffect(() => {
    if (!requested) return
    let active = true
    void loadLookup(requested).then((data) => {
      if (active) setResult({ file: requested, data })
    }).catch((error: unknown) => {
      if (active) setResult({ file: requested, error: error instanceof Error ? error.message : String(error) })
    })

    return () => { active = false }
  }, [requested, attempt])

  function switchEcosystem(value: Ecosystem) {
    if (value === ecosystem) return
    setEcosystem(value)
    setSearch({ kind: 'query', text: '' })
  }

  function selectNamedPackage(name: string) {
    setSearch({ kind: 'named', text: name })
  }

  const subject = project
    ? { kind: 'project' as const, root: project }
    : selectedPackage ? { kind: 'package' as const, root: selectedPackage } : undefined

  return (
    <Section
      id="lookup"
      layout="sidebar"
      className="lookup-section"
      title="Look up a package"
      copy={(
        <p className="section-copy">
          Each result lists a package's dependency repositories with their Scorecard score, how the score was found and the checks that scored 0. Packages are listed by name, not ranked.
        </p>
      )}
    >
      <div className="lookup-controls">
        <PackageSearch
          key={ecosystem}
          label={shortLabel}
          roots={roots}
          query={query}
          onChange={(text) => setSearch({ kind: 'query', text })}
          onSelect={(root) => setSearch({ kind: 'package', root })}
        />
        <SegmentedControl label="Ecosystem" options={order.map((value) => ({ value, label: ecosystems[value].label }))} value={ecosystem} onChange={switchEcosystem} />
        <div className="examples">
          <span>Examples</span>
          {examples.map((name) => (
            <button className="example" type="button" key={name} onClick={() => selectNamedPackage(name)}>{name}</button>
          ))}
        </div>
        <div className="lookup-feedback" aria-live="polite">
          {!requested && <p>Type a package name, or pick an example.</p>}
          {requested && !current && <p>Loading {shortLabel} {search.kind === 'project' ? 'project' : 'packages'}…</p>}
          {data && search.kind === 'project' && !project && <p>This project is missing from {file}.</p>}
          {data && term && !subject && !hasMatch && <p>No {shortLabel} package in the sample is named like “{query.trim()}”.</p>}
          {error && <p>{error} <button type="button" className="button" onClick={() => { setResult(undefined); setAttempt(attempt + 1) }}>Retry</button></p>}
          {data && subject && <p className="sr-only">Showing {subject.root[0]}.</p>}
        </div>
      </div>
      {data && subject && (
        <LookupResult
          key={`${ecosystem}:${subject.kind}:${subject.root[0]}:${subject.root[1]}`}
          subject={subject}
          data={data}
          summary={summary}
        />
      )}
    </Section>
  )
}
