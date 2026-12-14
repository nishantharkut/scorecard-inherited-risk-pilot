# scorecard-inherited-risk-pilot

A small, reproducible check of one question. If a project has a good OpenSSF Scorecard score, how many of the packages it depends on have a weak score, or no score at all?

It was written while preparing an application to the OpenSSF BEAR mentorship (inherited supply chain risk). It is a pilot with 11 packages, not a study.

## How it works

1. deps.dev gives the resolved dependency tree for one package version. For Go it gives the `go.mod` requirements instead, because deps.dev has no resolved graph for Go modules.
2. For each dependency the script takes the GitHub repository that deps.dev links to the package.
3. It asks the Scorecard API for that repository's score.
4. It asks OSV for known advisories for that exact version.
5. Every dependency gets one status: `scored`, `scored_via_slash`, `no_result` (HTTP 404 both ways), `no_repo` (deps.dev links no GitHub repository) or `error` (the request failed after retries).

## Run it

    python3 bear_probe.py npm express 4.21.2 results
    python3 summarize.py results

Python 3 and network access are enough. Supported ecosystems: npm, pypi, go, maven, cargo, nuget. Express takes a few minutes because each dependency needs three requests.

## A correction that changes the counts

For some repositories the Scorecard API answers HTTP 404 without a trailing slash and HTTP 200 with one. For example, on 14 Dec 2026 `github.com/certifi/python-certifi` returned 404, and `github.com/certifi/python-certifi/` returned 200 with a score. The upstream issue is ossf/scorecard-webapp#1087. A count of "missing Scorecard results" that treats every 404 as missing will be too high. The script retries a 404 with a trailing slash and records the result as `scored_via_slash`.

In this sample that changed 3 of 56 apparent gaps. They are two repositories: python-certifi, which appears in two dependency trees, and jshttp/fresh. It is a small share, but each one turns a "missing" dependency into a scored one, so it is worth checking before counting gaps at scale. Some 404s are also not stable over time, so two runs on different days can differ.

## Results (run on 14 Dec 2026)

Counts are for dependencies only. `root` is the Scorecard score of the package itself. `<5` counts scored dependencies below 5. `slash` counts results recovered by the trailing-slash retry. `adv` counts dependencies with OSV advisories for the resolved version.

```
package                              root  deps  scored noRes noRepo   <5 slash  adv
com.google.guava_guava-33.2.1-jre     8.8     6       5     0      1    1     0    0
django-5.0.7                          6.8     2       2     0      0    1     0    0
eslint-9.8.0                          6.6    88      78    10      0   66     0    0
express-4.21.2                        8.9    71      56    15      0   22     1    3
flask-3.0.3                           7.1     6       5     1      0    0     0    0
github.com_spf13_cobra-v1.8.1         5.4     4       3     0      1    2     0    0
jupyterlab-4.2.4                        7    79      69     8      2   20     1    0
org.apache.commons_commons-lang3-3.14.0    -     1       0     0      1    0     0    0
requests-2.32.3                       7.7     4       4     0      0    0     1    0
serde_json-1.0.120                    6.5    40      35     5      0   15     0    0
webpack-5.93.0                        6.9    83      69    14      0   53     0    0

dependencies: 384, with a Scorecard score: 326, no result: 53, no GitHub repo linked: 5
scored below 5: 180 of 326 (55%)
results that looked missing but returned a score with a trailing slash: 3 of 56 (5.4%)
```

Express 4.21.2 has a score of 8.9. Of its 71 dependencies, 56 have a score, 22 of those score below 5, and 15 have no result. All 15 are indirect: 15 of 40 indirect dependencies have none, against 0 of 31 direct ones.

## Limits

- Eleven packages is a pilot. It says nothing reliable about an ecosystem.
- Counts are package entries, not unique repositories. Several packages can share one repository.
- deps.dev resolves version ranges to the newest versions on the day of the run, so these are today's trees.
- The Go rows use declared `go.mod` requirements, not a resolved graph. Maven rows are few, and `no_repo` means deps.dev links no GitHub repository, so Scorecard cannot be asked.
- Some Cargo crates did not resolve on deps.dev (for example clap 4.5.9), so they are not in the sample.
- `no_result` means the API returned 404 both ways. It could mean the repository was never scanned, or something else. I did not check each case.
- Scorecard's public API omits the CI-Tests, Contributors and Dependency-Update-Tool checks (see the Scorecard README), so API scores are not the same as a local scan.
- The package-to-repository link comes from deps.dev and can be wrong for some packages.
- An OSV count says a version has advisories. It does not say how severe they are or whether the code is reachable.
- Scorecard measures a repository's practices. It does not measure the quality of its code.
