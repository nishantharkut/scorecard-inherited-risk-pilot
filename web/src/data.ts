export const studyEcosystems = ['npm', 'pypi', 'cargo'] as const
export type StudyEcosystem = (typeof studyEcosystems)[number]
export type Ecosystem = StudyEcosystem | 'maven' | 'go'
type Study<T> = Record<StudyEcosystem, T>

type Distribution = {
  values: number[]
  median: [value: number | null, low: number | null, high: number | null]
}
export type HiddenRisk = {
  label: string
  well: Distribution & { names?: string[]; scores?: number[]; counts?: number[]; projects?: number[] }
  rest: Distribution
}
export type OwnScore = {
  roots: number
  spearman: number | null
  bands: [lowerBound: number, projects: number, median: number | null][]
}
type ScoredAndLow = [scored: number, low: number]
export type Depth = { direct: ScoredAndLow; indirect: ScoredAndLow; indirect_only_median: number | null; roots: number }
export type Vulnerable = {
  well_roots: [roots: number, affected: number]
  other_roots: [roots: number, affected: number]
  low: [versions: number, with_advisory: number]
  high: [versions: number, with_advisory: number]
  odds_ratio: number | null
  odds_interval: [number, number] | null
}
export type FailingCheck = [check: string, results: Study<[low: number, scored: number]>]
export type FingerprintGroup = {
  label: string
  rows: [repository: string, projects: number, score: number, checks: (number | null)[]][]
}
export type OneCheckFix = {
  weak: number
  reproduced: number
  lifted_any: number
  lifted_any_unrounded: number
  branch_protection_did_not_run: number
  by_check: [check: string, lifted: number, eligible: number][]
}
export type MissingGroup = {
  key: string
  label: string
  parts: [label: string, count: number][]
  trees: [ok: number, failed: number]
}
export type MissingTreatment = 'exclude' | 'above' | 'below'
export type Summary = {
  collected: string
  repo_url: string
  ecosystems: Study<string>
  cutoffs: { low: number; well: number; minimum_dependencies: number }
  hidden_risk: Study<HiddenRisk>
  own_score: Study<OwnScore>
  depth: Study<Depth>
  vulnerable: Study<Vulnerable>
  checks_failing: FailingCheck[]
  shared_weak: { checks: string[]; groups: FingerprintGroup[] }
  one_check_fix: Study<OneCheckFix>
  missing: { groups: MissingGroup[]; recovered: number; lookups: number; distinct_repositories: number }
  choices: Study<[rootCutoff: number, minimum: number, projects: number, median: number | null][]>
  sensitivity: [cutoff: number, values: Study<Record<MissingTreatment, number | null>>][]
  lookup: {
    order: Ecosystem[]
    ecosystems: Record<Ecosystem, { label: string; file: string; examples: string[] }>
    checks: string[]
    status_labels: string[]
  }
}

export type Repository = [name: string, score: number | null, status: number, zeroChecks: number]
export type PackageRoot = [name: string, version: string, ownRepository: number, dependencies: number[]]
export type ProjectRoot = [name: string, ownRepository: number, dependencies: number[], members: string[]]
export type Lookup = { repos: Repository[]; packages: PackageRoot[]; projects: ProjectRoot[] }

async function loadData<T>(file: string): Promise<T> {
  try {
    const response = await fetch(`${import.meta.env.BASE_URL}data/${file}`)
    if (!response.ok) throw new Error(String(response.status))
    return await response.json() as T
  } catch {
    throw new Error(`Could not load ${file}. The page must be served over HTTP.`)
  }
}

export function loadSummary() {
  return loadData<Summary>('summary.json')
}

const lookupRequests = new Map<string, Promise<Lookup>>()

export function loadLookup(file: string) {
  const cached = lookupRequests.get(file)
  if (cached) return cached

  const request = loadData<Lookup>(file)
    .catch((error: unknown) => {
      lookupRequests.delete(file)
      throw error
    })
  lookupRequests.set(file, request)
  return request
}

const integers = new Intl.NumberFormat('en-US')
const percentages = new Intl.NumberFormat('en-US', { style: 'percent' })
const precisePercentages = new Intl.NumberFormat('en-US', {
  style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1,
})
const dates = new Intl.DateTimeFormat('en-GB', { dateStyle: 'long', timeZone: 'UTC' })

export const count = (value: number) => integers.format(value)
export const percent = (value: number | null) => value === null ? 'n/a' : percentages.format(value)
export const precisePercent = (value: number) => precisePercentages.format(value)
export const share = (part: number, total: number) => total ? part / total : 0
export const date = (iso: string) => dates.format(new Date(iso))
export const scoreText = (score: number) => score.toFixed(1)
export const correlation = (value: number | null) => value === null ? 'n/a' : value.toFixed(2).replace('-', '−')

export const joinWords = (items: string[]) =>
  items.length < 2 ? items.join('') : `${items.slice(0, -1).join(', ')} and ${items.at(-1)}`
