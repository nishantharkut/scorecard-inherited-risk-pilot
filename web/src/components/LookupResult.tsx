import { useState } from 'react'
import { ScoreStrip } from '../charts/ScoreStrip'
import { count, scoreText, type Lookup, type PackageRoot, type ProjectRoot, type Repository, type Summary } from '../data'
import { RepoLink } from './RepoLink'

const columns = ['Repository', 'Score', 'How it was found', 'Checks at 0'] as const
type Column = (typeof columns)[number]
type Sort = { column: Column; direction: 'ascending' | 'descending' }
type Row = { repository: Repository; status: string; checks: string[] }
const rowLimit = 12
const memberLimit = 8

function compareRows(a: Row, b: Row, { column, direction }: Sort) {
  const aScore = a.repository[1]
  const bScore = b.repository[1]
  const order = direction === 'ascending' ? 1 : -1
  const byName = a.repository[0].localeCompare(b.repository[0])
  switch (column) {
    case 'Repository':
      return order * byName
    case 'Score':
      if (aScore === null || bScore === null) return Number(aScore === null) - Number(bScore === null) || byName
      return order * (aScore - bScore) || byName
    case 'How it was found':
      return order * a.status.localeCompare(b.status) || byName
    case 'Checks at 0':
      return order * (a.checks.length - b.checks.length) || byName
  }
}

type Subject =
  | { kind: 'package'; root: PackageRoot }
  | { kind: 'project'; root: ProjectRoot }

export function LookupResult({ subject, data, summary }: { subject: Subject; data: Lookup; summary: Summary }) {
  const [sort, setSort] = useState<Sort>({ column: 'Repository', direction: 'ascending' })
  const [showAll, setShowAll] = useState(false)
  const cutoff = summary.cutoffs.low
  const name = subject.root[0]
  const [ownIndex, dependencies] = subject.kind === 'package'
    ? [subject.root[2], subject.root[3]]
    : [subject.root[1], subject.root[2]]
  const own = data.repos[ownIndex]
  const repositories = dependencies.map((index) => data.repos[index])
  const below = repositories.filter(([, score]) => score !== null && score < cutoff).length
  const unscored = repositories.filter(([, score]) => score === null).length
  const rows = repositories.map((repository) => ({
    repository,
    status: summary.lookup.status_labels[repository[2]],
    checks: summary.lookup.checks.filter((check, index) =>
      check !== 'Branch-Protection' && (repository[3] & (1 << index)) !== 0,
    ),
  }))
  rows.sort((a, b) => compareRows(a, b, sort))
  const visible = showAll ? rows : rows.slice(0, rowLimit)

  function sortBy(column: Column) {
    setSort((previous) => ({
      column,
      direction: previous.column === column && previous.direction === 'ascending' ? 'descending' : 'ascending',
    }))
  }

  return (
    <article className="panel lookup-result" aria-labelledby="result-name">
      <header className="result-heading">
        <h3 id="result-name">{name}</h3>
        {subject.kind === 'package' && <span className="version">{subject.root[1]}</span>}
      </header>
      {subject.kind === 'project' && (
        <p className="project-members">
          {count(subject.root[3].length)} packages in this repository: {subject.root[3].slice(0, memberLimit).join(', ')}{subject.root[3].length > memberLimit && ', …'}
        </p>
      )}
      <dl className="result-facts">
        <div><dt>Own score</dt><dd>{own?.[1] == null ? 'No score' : scoreText(own[1])}</dd></div>
        <div><dt>Dependency repositories</dt><dd>{count(repositories.length)}</dd></div>
        <div><dt>Below {cutoff}</dt><dd>{count(below)}</dd></div>
        <div><dt>Without a score</dt><dd>{count(unscored)}</dd></div>
      </dl>
      <p className="own-repo">Own repository: {own ? <RepoLink repository={own[0]} /> : 'No repository link'}</p>
      <div className="result-chart">
        <p className="chart-title">Dependency repository scores</p>
        <ScoreStrip repositories={repositories} cutoff={cutoff} />
      </div>
      <table className="result-table" role="table" aria-label="Dependency repositories">
        <thead role="rowgroup">
          <tr role="row">
            {columns.map((column) => (
              <th role="columnheader" key={column} scope="col" className={column === 'How it was found' ? 'lookup-status' : undefined} aria-sort={sort.column === column ? sort.direction : undefined}>
                <button type="button" onClick={() => sortBy(column)}>
                  {column}
                  <span aria-hidden="true">{sort.column === column ? (sort.direction === 'ascending' ? '↑' : '↓') : '↕'}</span>
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup">
          {visible.map(({ repository: [repo, score], status, checks }) => (
            <tr key={repo} role="row">
              <td role="cell"><RepoLink repository={repo} /></td>
              <td role="cell">
                {score === null ? 'No score' : (
                  <div className="score-cell">
                    <span className="score-meter" aria-hidden="true">
                      <span className={score < cutoff ? 'fill-weak' : 'fill-sound'} style={{ width: `${score * 10}%` }} />
                    </span>
                    <span className="mono">{scoreText(score)}</span>
                    {score < cutoff && <span className="weak-text">below {cutoff}</span>}
                  </div>
                )}
              </td>
              <td role="cell" className="lookup-status">{status}</td>
              <td role="cell">
                {checks.length ? <span className="check-list">{checks.join(', ')}</span> : 'None'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!repositories.length && <p className="lookup-note">No dependency repositories in the sample for this {subject.kind}.</p>}
      {rows.length > rowLimit && (
        <button type="button" className="button show-all" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
          {showAll ? `Show first ${rowLimit} repositories` : `Show all ${count(rows.length)} repositories`}
        </button>
      )}
      <p className="lookup-note">
        Branch-Protection is left out of the checks at 0, because a -1 result usually means a protected branch the public scan cannot see (<a href="https://github.com/ossf/wg-bear/issues/106">wg-bear #106</a>).
      </p>
    </article>
  )
}
