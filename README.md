# Scorecard inherited risk pilot

[![CI](https://github.com/nishantharkut/scorecard-inherited-risk-pilot/actions/workflows/ci.yml/badge.svg)](https://github.com/nishantharkut/scorecard-inherited-risk-pilot/actions/workflows/ci.yml)

An OpenSSF BEAR pilot on inherited software supply-chain risk. It asks which security checks score low, how often well-scored projects depend on weak or vulnerable packages, and which weak repositories many projects share.

The main run resolved **20,787 dependency trees** across npm, PyPI and Cargo. It sampled the top 5,000 packages by downloads and the top 5,000 by dependent repositories in each ecosystem from ecosyste.ms. The pipeline joins dependency trees and source links from deps.dev with repository scores from OpenSSF Scorecard and exact-version advisories from OSV. Cargo lockfiles recovered 2,554 trees that deps.dev did not resolve. The [earlier five-ecosystem pilot](docs/first-run-2026-12-14.md) also covers Maven and Go.

## A result worth following

The pilot initially suggested that npm roots selected by downloads had more weak dependencies than roots selected by dependents. With the same eligibility rule and a larger sample, the medians converged.

| Packages per ranking | Median weak share, downloads | Median weak share, dependents |
|---|---:|---:|
| 500 | 57% | 37% |
| 5,000 | 62% | 63% |

Both comparisons use well-scored roots with at least five scored dependency repositories. The main Q2 table below uses a minimum of ten. See the ranking sections of the [first report](reports/analyze-npm-pypi.txt) and the [expanded report](reports/analyze-npm-pypi-top5000.txt).

## How package data becomes a result

```mermaid
flowchart TD
    subgraph collect["1. Resolve the sample"]
        direction LR
        ranked["Download and dependent rankings"] --> trees["deps.dev trees<br/>Cargo lockfiles for failed Cargo trees"]
    end

    subgraph join["2. Join by two different keys"]
        direction LR
        scores["Source repository → Scorecard"] ~~~ osv["Exact package version → OSV"]
    end

    snapshots["Save trees, repository scores and advisory counts as CSV"]

    subgraph compare["3. Compare the results"]
        direction LR
        reports["Offline reports for the three study questions"] ~~~ guac["Syft and GUAC cross-check on selected roots"]
    end

    collect --> join
    join --> snapshots
    snapshots --> compare
```

The joins use different units. OSV checks package versions, Scorecard scores repositories, and Q2 counts each linked dependency repository once per root. The GUAC comparison is a cross-check on selected roots.

## Question 1: which checks are weak

Share of distinct repositories in the resolved trees scoring below 5 on each check. The denominator includes repositories with an applicable result for that check, including roots.

| Check | npm | PyPI | Cargo |
|---|---:|---:|---:|
| CII-Best-Practices | 100% | 99% | 100% |
| Fuzzing | 99% | 94% | 91% |
| SAST | 92% | 88% | 97% |
| Pinned-Dependencies | 79% | 81% | 90% |
| Code-Review | 86% | 71% | 74% |
| Maintained | 82% | 63% | 77% |
| Security-Policy | 64% | 77% | 88% |

The full reports include Branch-Protection. The table omits it because its inconclusive results often reflect that a public scan cannot read a protected branch ([wg-bear #106](https://github.com/ossf/wg-bear/issues/106)).

## Question 2: hidden risk under well scored projects

A weak dependency repository scores below 5. For each root with at least 10 scored dependency repositories, I calculate the share below 5, then take the median across roots. The root's own repository is excluded. The bracketed values are exploratory 2,000-round bootstrap intervals because roots share dependencies.

| Ecosystem | Root score | Roots | Median weak share |
|---|---|---:|---:|
| npm | 7 or more | 47 | 65% [60 to 70] |
| npm | below 7 | 690 | 83% [82 to 84] |
| PyPI | 7 or more | 76 | 17% [14 to 21] |
| PyPI | below 7 | 648 | 20% [19 to 22] |
| Cargo | 7 or more | 44 | 53% [50 to 56] |
| Cargo | below 7 | 1,226 | 50% [50 to 51] |

Among the 167 roots scoring at least 7, at least one weak dependency repository appeared under 47 of 47 npm, 68 of 76 PyPI, and 44 of 44 Cargo roots. Among roots with at least five weak dependency repositories, the median share reached only indirectly was about 80% in each ecosystem.

**OSV advisories.** Among well-scored roots with at least 10 OSV-checked dependency versions, at least one version had an advisory for 9 of 53 npm, 13 of 85 PyPI and 24 of 51 Cargo roots. See the primary reports below for advisory rates, threshold sensitivity and the effects of missing scores.

## Question 3: shared weak points

The weak repositories under the most roots:

| npm and PyPI | Roots | Score | Cargo | Roots | Score |
|---|---:|---:|---|---:|---:|
| benjaminp/six | 353 | 3.7 | dtolnay/quote | 2,235 | 4.3 |
| raynos/function-bind | 320 | 4.5 | rust-lang/cfg-if | 1,652 | 3.9 |
| inspect-js/hasown | 313 | 3.8 | cuviper/autocfg | 1,028 | 3.3 |

The counts are distinct root repositories, ranked by that count. A package with no linked repository is not counted as a root.

All 20 repositories in the two top-ten groups scored 0 on CII-Best-Practices and SAST. The analysis reports the checks behind a score so readers can see what Scorecard observed.

## One-check score simulation

I reconstructed all 11,885 published scores from their component checks and risk weights. I then set each check to 10 in turn with the other inputs held fixed. The table shows how often a repository crossed the threshold of 5 in the simulation. The calculation does not measure how much work a score change would take.

| | npm | PyPI | Cargo |
|---|---:|---:|---:|
| Weak dependency repositories | 3,089 | 1,106 | 1,620 |
| Published score reaches 5 with one check at 10 | 637 (21%) | 417 (38%) | 347 (21%) |
| Same, using the unrounded score | 617 | 405 | 341 |
| Check that lifts the most | Code-Review (526 of 3,076 eligible) | Token-Permissions (325 of 788) | Token-Permissions (259 of 988) |

A check is eligible if it ran and scored below 10. The primary reports include all outcomes, including results before Scorecard rounds the aggregate.

## Checks and limitations

- **Sampling.** The first npm pilot suggested a higher median weak share on the downloads list than on the dependents list. At 5,000 per ranking, the medians were 62% and 63% at the same minimum of five scored dependency repositories, so the initial conclusion did not hold. The sample favors popular packages.
- **Resolution.** deps.dev failed to resolve 1,109 npm/PyPI trees and 2,586 Cargo trees. The Cargo fallback recovered 2,554. Of 150 trees both sources could resolve, 64 matched on package names and versions. [Cargo comparison](reports/cargo-validate-2026-12-17.txt) · [Other data-source checks](docs/checks.md)
- **Repository links and stale scores.** Repository links can misidentify a package's source, and case or trailing slashes can affect Scorecard results. Correcting stale scores changed the well-scored root medians from 65%, 17% and 53% to 64%, 17% and 52% for npm, PyPI and Cargo, with different eligible counts. [Stale-score recheck](reports/stale-impact-2026-12-17.txt)
- **Syft and GUAC.** The npm–PyPI gap remained in the lockfile/Syft cross-check on 113 roots. GUAC also showed a higher median weak share in npm than PyPI. Its older Scorecard data changed individual classifications. [Lockfile and Syft comparison](reports/tree-compare-2026-12-17.txt) · [GUAC comparison](reports/guac-question-2-2026-12-17.txt)
- **What the measurements cover.** Scorecard skips some checks. OSV counts advisories on exact versions. Severity and reachability are outside this analysis.

Primary reports: [npm and PyPI](reports/analyze-npm-pypi-top5000.txt) · [Cargo with lockfile fallback](reports/analyze-cargo-top5000-lock.txt) · [Cargo from deps.dev alone](reports/analyze-cargo-top5000.txt).

## Reproduce

Python 3.11 or later. After the dependencies are installed, `make reproduce` and `make test` run offline from the saved data. The dated CSVs from the live checks are collection records and are not rebuilt.

```sh
pip install -e '.[dev]'
make reproduce   # rebuilds the text reports in reports/
make test        # includes checks that the rebuilt reports match the saved ones
```

To collect fresh data (network, a few hours for 5,000 per ranking), run from the repository root:

```sh
mkdir -p data/my-run
python -m bear_pilot sample data/my-run/sample.csv 5000 npm pypi cargo
python -m bear_pilot collect data/my-run/sample.csv data/my-run --workers 16
python -m bear_pilot analyze data/my-run
```

The main run collected Cargo separately before applying its lockfile fallback. Set `GITHUB_TOKEN` if needed to raise GitHub's rate limit for exact-name lookups. Use `collect --resume` with the same sample to reuse completed lookups. See the [data-source notes](docs/checks.md) for the live checks and their saved outputs.

## Related work

- Zahan et al. compared Scorecard practices in npm and PyPI ([2023](https://arxiv.org/abs/2208.03412)) and linked scores to vulnerabilities ([2022](https://arxiv.org/abs/2210.14884), [2025](https://arxiv.org/abs/2504.14026)). The two vulnerability papers report different strengths of association.
- Decan, Mens and Constantinou (MSR 2018) traced how vulnerabilities spread through npm dependencies.
- Yu et al. (DSN 2024) measured how often SBOM generators disagree.

## Layout

- `src/bear_pilot/` contains the CLI, data collection and analysis. `tools/` contains the cross-checks.
- `data/` contains snapshots and collection logs. `reports/` contains the analysis and live-check results.
- `docs/` contains the first run and the detailed data-source notes.

[MIT license](LICENSE)
