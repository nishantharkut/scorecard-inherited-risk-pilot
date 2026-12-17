import { useEffect, useLayoutEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Header } from './components/Header'
import { loadSummary, type StudyEcosystem, type Summary } from './data'
import { Answer } from './sections/Answer'
import { Checks } from './sections/Checks'
import { Cutoffs } from './sections/Cutoffs'
import { Depth } from './sections/Depth'
import { Vulnerable } from './sections/Vulnerable'
import { Lookup, type LookupSelection } from './sections/Lookup'
import { Method } from './sections/Method'
import { Missing } from './sections/Missing'
import { OneFix } from './sections/OneFix'
import { Shared } from './sections/Shared'
import './index.css'

function Explorer({ summary }: { summary: Summary }) {
  const [lookup, setLookup] = useState<{ selection: LookupSelection; request: number }>()

  useLayoutEffect(() => {
    const hash = window.location.hash.slice(1)
    if (hash) document.getElementById(hash)?.scrollIntoView()
  }, [])

  useLayoutEffect(() => {
    if (!lookup) return
    const section = document.getElementById('lookup')
    if (window.location.hash !== '#lookup') window.history.pushState(null, '', '#lookup')
    section?.scrollIntoView()
    section?.querySelector('input')?.focus({ preventScroll: true })
  }, [lookup])

  function selectProject(ecosystem: StudyEcosystem, project: number) {
    setLookup((previous) => ({ selection: { ecosystem, project }, request: (previous?.request ?? 0) + 1 }))
  }

  return (
    <>
      <a className="skip-link" href="#answer-title">Skip to content</a>
      <Header />
      <main className="container">
        <Answer summary={summary} onSelect={selectProject} />
        <Lookup key={lookup?.request} summary={summary} selection={lookup?.selection} />
        <Checks summary={summary} />
        <Shared summary={summary} />
        <OneFix summary={summary} />
        <Depth summary={summary} />
        <Vulnerable summary={summary} />
        <Missing summary={summary} />
        <Cutoffs summary={summary} />
      </main>
      <Method summary={summary} />
    </>
  )
}

function App() {
  const [summary, setSummary] = useState<Summary>()
  const [error, setError] = useState<string>()

  useEffect(() => {
    void loadSummary().then(setSummary).catch((failure: unknown) => {
      setError(failure instanceof Error ? failure.message : String(failure))
    })
  }, [])

  if (summary) return <Explorer summary={summary} />

  return (
    <main className="container loading-page">
      <h1>Inherited Scorecard risk</h1>
      <p role={error ? 'alert' : 'status'}>{error ?? 'Loading the study…'}</p>
    </main>
  )
}

const element = document.getElementById('root')
if (element) createRoot(element).render(<App />)
