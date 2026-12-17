# Scorecard inherited risk pilot

[![CI](https://github.com/nishantharkut/scorecard-inherited-risk-pilot/actions/workflows/ci.yml/badge.svg)](https://github.com/nishantharkut/scorecard-inherited-risk-pilot/actions/workflows/ci.yml)

A pilot for the OpenSSF BEAR mentorship. The question: when a package has a good OpenSSF Scorecard score, how many of the repositories it depends on score low or have no score at all?

The main run (17 December 2026) takes the top 5,000 packages by downloads and the top 5,000 by dependent repositories in npm, PyPI and Cargo, from ecosyste.ms. Dependency trees and repository links come from deps.dev, scores from the public Scorecard API and advisories from OSV. 20,787 trees resolved (14,011 in npm and PyPI, 6,776 in Cargo, of which 2,554 came from `cargo` after deps.dev failed), and 15,943 distinct repositories were looked up. An earlier, smaller run on 14 December also covers Maven and Go ([docs/first-run-2026-12-14.md](docs/first-run-2026-12-14.md)).

"Weak" below means a Scorecard score below 5. "Well scored" means a root project scoring 7 or more. Both cutoffs are mine.

## Question 1: which checks are weak

The share of repositories below 5 on each check, among the distinct repositories in the resolved trees (roots included) that have a numeric result for that check. Results of -1, meaning inconclusive or not run, are left out:

| Check | npm | PyPI | Cargo |
|---|---:|---:|---:|
| CII-Best-Practices | 100% | 99% | 100% |
| Fuzzing | 99% | 94% | 91% |
| SAST | 92% | 88% | 97% |
| Pinned-Dependencies | 79% | 81% | 90% |
| Code-Review | 86% | 71% | 74% |
| Maintained | 82% | 63% | 77% |
| Security-Policy | 64% | 77% | 88% |

Branch-Protection is left out of this table (the reports include it). Its -1 results are mostly inconclusive, often a protected branch the public scan cannot read (wg-bear #106, ossf/scorecard#5571), so a share below 5 would be inconclusive rather than informative.

## Question 2: hidden risk under well scored projects

For each root project with at least 10 scored dependency repositories, I take the share of those repositories that are weak, then the median across roots. One root per repository, and the root's own repository is left out. The interval is a 2,000-round bootstrap (seed 2027). Roots share dependencies, so it is rough, and I also checked the result with the most shared repositories removed (below).

| Ecosystem | Root score | Roots | Median weak share |
|---|---|---:|---:|
| npm | 7 or more | 47 | 65% [60 to 70] |
| npm | below 7 | 690 | 83% [82 to 84] |
| PyPI | 7 or more | 76 | 17% [14 to 21] |
| PyPI | below 7 | 648 | 20% [19 to 22] |
| Cargo | 7 or more | 44 | 53% [50 to 56] |
| Cargo | below 7 | 1,226 | 50% [50 to 51] |

Two things stand out. With the weak cutoff at 5, the median well scored npm project draws most of its dependency repositories from weak ones, while the median well scored PyPI project does not. And a project's own score says little about its dependencies. Across all roots with 10 or more scored dependency repositories, the rank correlation between a root's own score and its weak share is -0.26 in npm (737 roots), -0.14 in PyPI (724) and -0.03 in Cargo (1,270).

**Depth.** For scored roots with 5 or more weak dependency repositories, the median share of them reached only through indirect dependencies is 80% in npm (955 roots), 80% in PyPI (286) and 82% in Cargo (1,224). Across each ecosystem, the distinct indirect dependency repositories are about as often weak as the direct ones in npm (84% against 82%) and Cargo (82% against 83%), and less often in PyPI (51% against 61%). The two sets overlap. For these roots, a study that stopped at direct dependencies would miss most of the weak repositories.

Removing the 10 most shared weak repositories from every project's dependencies moves the medians only a little: npm 65 to 64% (47 to 45 projects still eligible), PyPI 17 to 13% (76 to 73), Cargo 53 to 45% (44 to 42) (`SHARED REPOSITORIES REMOVED` in the reports). **Vulnerable dependencies.** The listing asks about low-scoring or vulnerable packages. For dependency package versions with an OSV advisory, the rate is lower under weak repositories than under better scored ones in npm and PyPI: npm 2.1% against 5.0% (odds ratio 0.41, interval 0.25 to 0.68) and PyPI 1.5% against 5.5% (0.25, 0.11 to 0.50). In Cargo it is 5.4% against 5.8% (0.92, 0.55 to 1.48), so Cargo shows no difference. The intervals resample whole repositories, because versions of one repository share its score, and the ratios are not adjusted for package age or popularity. Among projects scoring 7 or more with OSV results for 10 or more distinct dependency versions, 9 of 53 in npm (17%), 13 of 85 in PyPI (15%) and 24 of 51 in Cargo (47%) depend on at least one version with an advisory (`ADVISORIES AND REPOSITORY SCORE` and `OSV ADVISORIES` in the reports).

The level depends strongly on the cutoff, and the word "most" for npm holds only from a cutoff of 5: at 4 the npm median is 51% (44% if unscored repositories count as fine). The other two choices matter much less: with the root cutoff at 6, 7 or 8 and the minimum at 5, 10 or 20 scored dependency repositories, the npm median stays between 55% and 68%, PyPI between 14% and 24% and Cargo between 50% and 56% (`OTHER CHOICES` in the reports). What holds in every one of the nine combinations is the order, npm above Cargo above PyPI. The npm and PyPI gap holds across the cutoffs I tried, with the root cutoff at 7 and the minimum at 10 scored dependency repositories. With the weak cutoff at 4, 5 or 6 the npm median is 51, 65 or 86% and the PyPI median 7, 17 or 35%. At cutoff 5, counting every linked repository without a score as fine or as weak moves npm between 57 and 70% and PyPI between 16 and 26%. A second pipeline, Syft and GUAC instead of deps.dev, gave the same direction on 24 roots picked earlier by their API scores, although only 13 of them also score 7 or more in GUAC, which imports its scores from deps.dev ([docs/checks.md](docs/checks.md)).

## Question 3: shared weak points

The weak repositories under the most roots:

| npm and PyPI | Roots | Score | Cargo | Roots | Score |
|---|---:|---:|---|---:|---:|
| benjaminp/six | 353 | 3.7 | dtolnay/quote | 2,235 | 4.3 |
| raynos/function-bind | 320 | 4.5 | rust-lang/cfg-if | 1,652 | 3.9 |
| inspect-js/hasown | 313 | 3.8 | cuviper/autocfg | 1,028 | 3.3 |

The counts are distinct root repositories, ranked by that count. A package with no linked repository is not counted as a root.

All 10 most shared weak repositories in each ecosystem group score 0 on CII-Best-Practices and SAST, and 1 of the 20 has Maintained of 5 or more. Those zeros alone do not explain the low scores: with CII-Best-Practices and SAST both at 10, benjaminp/six would still be at 4.7. A low score says which practices Scorecard could not see, not that the code is unsafe, so a public report should list the checks behind a score before it names a repository.

## One-check score simulation

To point at where help would count without ranking maintainers, I asked which single check would move a weak repository over the line. I rebuilt each weak dependency repository's aggregate from its checks with Scorecard's risk weights (Critical 10, High 7.5, Medium 5, Low 2.5, over the checks that ran). The rebuilt score equals the published one for all 11,885 scored lookup records in the two snapshots. Then I set one check at a time to 10, keeping every other check and the set of checks that ran unchanged. This is score arithmetic, not a measured fix: a 10 can take several changes, and one change can move several checks.

| | npm | PyPI | Cargo |
|---|---:|---:|---:|
| Weak dependency repositories | 3,089 | 1,106 | 1,620 |
| Published score reaches 5 with one check at 10 | 637 (21%) | 417 (38%) | 347 (21%) |
| Same, using the unrounded score | 617 | 405 | 341 |
| Check that lifts the most | Code-Review (526 of 3,076 eligible) | Token-Permissions (325 of 788) | Token-Permissions (259 of 988) |

Eligible means the check ran and scored below 10. Token-Permissions and Pinned-Dependencies are usually set in workflow files, while Code-Review is a change in how a project merges. A repository can be lifted by more than one check. Branch-Protection counts in the published score, so it is included, but it did not run for 490 of the weak npm repositories, 302 in PyPI and 351 in Cargo, and its row covers only the rest. Section `ONE-CHECK SCORE SIMULATION` of the reports lists the top 8 checks per ecosystem.

## Missing data

Without retries, more than one repository in ten would wrongly look unscored (1,340 of 11,713 in npm and PyPI, 456 of 4,274 in Cargo). The plain API address returned 404 for repositories that are scored under their canonical GitHub name (1,042 in npm and PyPI, 309 in Cargo) or that are found only with a trailing slash (298 and 147). After both retries, 2,455 of 11,713 npm and PyPI repositories and 1,556 of 4,274 Cargo repositories still have no result.

Some scores are stale without any error. The API is case-sensitive (ossf/scorecard-webapp#788), and a lowercased name can return an old scan with status 200, so a retry that only runs after a 404 never fires. `tools/stale_recheck.py` looks up every repository whose scan predates 14 June 2026 under its canonical GitHub name. Of the 234 such repositories in the two top-5,000 snapshots (241 across all snapshots), 99 have a newer result under the canonical name and 45 of those fall on the other side of 5 (40 drop below it). 68 more are not found by GitHub at lookup time but still return a score, mostly from September 2022. Correcting both moves the npm median from 65% to 64% (45 roots instead of 47), leaves PyPI unchanged and moves Cargo from 53% to 52% (`reports/stale-impact-2026-12-17.txt`).

Trees fail too: 1,109 of 15,120 in npm and PyPI and 2,586 of 6,808 in Cargo did not resolve on deps.dev. `tools/failed_tree_reasons.py` recorded why for every failed Cargo tree. For 2,432 of them deps.dev reports that a dependency version has no candidates, and 1,750 of those 2,432 are releases from the six months before 14 December, so deps.dev trees alone under-represent recent Cargo releases (`reports/failed-tree-reasons-cargo-2026-12-17.csv`). I resolved 2,554 of the 2,586 with `cargo generate-lockfile` (`tools/cargo_lock_fallback.py`, `data/2026-12-17-cargo-top5000-lock/`), which leaves 32 unresolved, and the Cargo figures above use that combined set. `cargo` resolves today's versions, so it is a different measurement from deps.dev: on 150 Cargo trees both could resolve, the package and version sets are identical for 64 and the names for 68 (`reports/cargo-validate-2026-12-17.txt`). The deps.dev-only Cargo run is kept in `reports/analyze-cargo-top5000.txt` (23 well scored projects, median 50%).

## Checks on the data sources

Each of these started from a question someone raised in wg-bear or in an upstream tracker. Details and numbers are in [docs/checks.md](docs/checks.md).

- **deps.dev stopped building graphs on 14 December** (google/deps.dev#427, raised for the study in wg-bear #44). Two days later every sampled default release dated 14 December or later had no graph: 74 of 875 npm and 64 of 728 PyPI packages. Could a lockfile recover them? It did for all 138, and for 53 of the 99 with dependencies the set matched the earlier deps.dev tree exactly.
- **The Scorecard API serves cached 404s.** 14 of 18 trailing-slash repositories still returned 404 at the plain address on 16 December, which looks like ossf/scorecard-webapp#1087. On a random 400, the score and date matched for all 354 repositories that answered both with and without `?nocache=1`, and 4 plain 404s were recovered only by the cache-busting request.
- **The npm–PyPI gap holds with lockfiles.** I resolved lockfiles with npm or uv for 113 well scored roots (47 npm, 66 PyPI) and made SBOMs with Syft. The median weak share is 68% from lockfiles and 65% from deps.dev for npm, and 19% and 17% for PyPI. The share differs by more than 10 percentage points for 2 npm and 4 PyPI roots. Exact release links cover 5,542 of 5,864 npm and 1,366 of 1,811 PyPI lockfile dependency occurrences, counted once per release per root. A release without an exact repository match is left out of the lockfile score calculation. [Comparison report](reports/tree-compare-2026-12-17.txt)
- **GUAC agrees on the gap using older scores.** With GUAC's package-level repository links and scores, the median weak share is 66% for npm and 23% for PyPI. Using API scores for the same repositories brings these to 62% and 17%. Every GUAC score is dated 24 August 2026, as wg-bear #94 found, and 103 of 1,497 repositories scored both ways fall on opposite sides of 5. GUAC also rejects a Syft SBOM made with `syft ./` ("purl is missing name") and still exits 0. Setting `--source-name` works around it. [Comparison report](reports/guac-question-2-2026-12-17.txt)
- **Syft read the lockfiles correctly.** Following the check proposed in wg-bear #115, I compared each SBOM with its lockfile: 698 of 698 packages, same versions.
- **A result of mine that did not replicate.** With a minimum of 5 scored dependency repositories, the first run's downloads list gave a higher median for well scored npm roots than the dependents list (57% against 37%, 9 and 6 roots). In the top-5,000 run, with the same minimum, the point estimates are 62% and 63% (54 and 44 roots), and at a minimum of 10 both are 64%.

## Reproduce

Python 3.11 or later. After the dependencies are installed, `make reproduce` and `make test` run offline from the saved data. The dated CSVs from the live checks are collection records and are not rebuilt.

```sh
pip install -e '.[dev]'
make reproduce   # rebuilds the text reports in reports/
make test        # includes checks that the rebuilt reports match the saved ones
make site        # the web explorer in web/dist (needs Node 22)
```

To collect fresh data (network, a few hours for 5,000 per ranking), run from the repository root:

```sh
mkdir -p data/my-run
python -m bear_pilot sample data/my-run/sample.csv 5000 npm pypi cargo
GITHUB_TOKEN=... python -m bear_pilot collect data/my-run/sample.csv data/my-run --workers 16
python -m bear_pilot analyze data/my-run
```

The 17 December run used these steps with the Cargo sample collected separately. `make live` reruns the network checks. `GITHUB_TOKEN` is optional and raises GitHub's rate limit for the exact-name lookups.

Rerun `collect` with `--resume` and the same sample to reuse completed lookups. In `repos.csv`, `error` means a lookup failed and `no_result` means Scorecard returned 404 after its fallbacks.

## Limits

- Both top lists select popular packages, and the resolved samples contain many small trees, so this is not a random sample of each ecosystem.
- Repository links come from deps.dev and can be wrong.
- A score from the API can come from an old scan. The CSVs record the scan date and version.
- Scorecard's weekly scans skip some checks, so aggregate scores rest on different sets of checks (wg-bear #106).
- OSV counts are advisories on exact versions, not severity or reachability.

## Related work

- Zahan et al. compared Scorecard practices in npm and PyPI ([2023](https://arxiv.org/abs/2208.03412)) and linked scores to vulnerabilities ([2022](https://arxiv.org/abs/2210.14884), [2025](https://arxiv.org/abs/2504.14026)). The two vulnerability papers report different strengths of association.
- Decan, Mens and Constantinou (MSR 2018) traced how vulnerabilities spread through npm dependencies.
- Yu et al. (DSN 2024) measured how often SBOM generators disagree.

## Layout

- `src/bear_pilot/`: the CLI, API clients and analysis.
- `tools/`: the network checks (`make live` and the stale and failed-tree rechecks), the GUAC comparison, the SBOM check and the stale-score impact (offline, part of `make reproduce`), and the data export for the web explorer.
- `data/`: the snapshots, with their collection logs.
- `reports/`: the text reports `make reproduce` writes, and the dated CSVs from the network checks.
- `web/`: the explorer page (React and TypeScript, built by `make site` from `tools/site_data.py`).
- `docs/`: the first run and the data-source checks in detail.

[MIT license](LICENSE)
