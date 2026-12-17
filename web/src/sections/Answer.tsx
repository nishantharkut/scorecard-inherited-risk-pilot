import { useState } from 'react'
import { MarkKey } from '../charts/Marks'
import { Swarm } from '../charts/Swarm'
import { correlation, count, percent, studyEcosystems, type Summary, type StudyEcosystem } from '../data'

export function Answer({ summary, onSelect }: {
  summary: Summary
  onSelect: (eco: StudyEcosystem, project: number) => void
}) {
  const [showRest, setShowRest] = useState(false)
  const [markWeak, setMarkWeak] = useState(false)
  const { hidden_risk: risk, own_score: ownScore, cutoffs } = summary
  const { low, well, minimum_dependencies: minimum } = cutoffs
  const npmMedian = risk.npm.well.median[0]

  return (
    <section className="hero" id="answer" aria-labelledby="answer-title">
      <div className="hero-intro">
        <h1 id="answer-title" tabIndex={-1}>Well scored npm projects still depend mostly on weak repositories</h1>
        <p className="lead">
          {npmMedian === null
            ? 'In npm, the median is n/a.'
            : `In npm, half of the projects scoring ${well} or more draw ${percent(npmMedian)} or more of their dependency repositories from repositories scoring below ${low}.`}
          {' '}In PyPI the median is {percent(risk.pypi.well.median[0])}, in Cargo {percent(risk.cargo.well.median[0])}.
          A project's own score barely predicts this: the rank correlation is {correlation(ownScore.npm.spearman)} in npm, {correlation(ownScore.pypi.spearman)} in PyPI and {correlation(ownScore.cargo.spearman)} in Cargo.
        </p>
      </div>
      <div className="hero-aside">
        <div className="aside-summary">
          <dl className="key-figures" aria-label="Study cutoffs">
            <div>
              <dt>Own score (well scored)</dt>
              <dd>{well}+</dd>
            </div>
            <div>
              <dt>Dependency score (weak)</dt>
              <dd>&lt; {low}</dd>
            </div>
            <div>
              <dt>Scored dependencies</dt>
              <dd>{minimum}+</dd>
            </div>
          </dl>
        </div>
      </div>
      <figure className="section-figure hero-figure">
        <div className="hero-strips">
          <div className="hero-chart-heading">Share of dependency repositories scoring below {low}</div>
          {studyEcosystems.map((eco) => {
            const data = risk[eco]
            const [median, lower, upper] = data.well.median
            return (
              <div className="swarm-row" key={eco}>
                <div className="swarm-label">
                  <MarkKey eco={eco} label={data.label} />
                  <span>{count(data.well.values.length)} projects</span>
                </div>
                <Swarm
                  eco={eco} data={data} cutoff={low} showRest={showRest} markWeak={markWeak}
                  select={(project) => onSelect(eco, project)}
                />
                <div className="swarm-stat">
                  <div className="swarm-median">
                    {median === null ? 'n/a' : percent(median)}
                  </div>
                  <div>median, 95% interval {lower === null || upper === null ? 'n/a' : `${percent(lower).slice(0, -1)} to ${percent(upper)}`}</div>
                </div>
              </div>
            )
          })}
          <div className="swarm-options">
            <label><input type="checkbox" checked={showRest} onChange={(event) => setShowRest(event.target.checked)} />Show projects scoring below {well}</label>
            <label><input type="checkbox" checked={markWeak} onChange={(event) => setMarkWeak(event.target.checked)} />Mark projects where half or more are weak</label>
          </div>
        </div>
        <figcaption>
          Each dot is a project scoring {well} or more with at least {minimum} scored dependency repositories, placed by the share of those scoring below {low}.
          The band is a bootstrap 95% interval, which is rough because projects share dependencies.
        </figcaption>
      </figure>
    </section>
  )
}
