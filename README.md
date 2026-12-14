# scorecard-inherited-risk-pilot

A small, reproducible check of one question. If a project has a good OpenSSF Scorecard score, how many of the packages it depends on have a weak score, or no score at all?

It was written while preparing an application to the OpenSSF BEAR mentorship (inherited supply chain risk). It is a pilot with 11 packages, not a study.

## How it works

1. deps.dev gives the resolved dependency tree for one package version. For Go it gives the `go.mod` requirements instead, because deps.dev has no resolved graph for Go modules.
2. For each dependency the script takes the GitHub repository that deps.dev links to the package.
3. It asks the Scorecard API for that repository's score. If the answer is 404 it retries with a trailing slash, and then with the exact repository name from the GitHub API.
4. It asks OSV for known advisories for that exact version.
5. Every dependency gets one status: `scored`, `scored_via_slash`, `scored_via_canonical_name`, `no_result` (404 every way), `no_repo` (deps.dev links no GitHub repository, or the link is not a repository) or `error` (a request failed after retries).

## Run it

    export GITHUB_TOKEN=...   # optional, avoids GitHub's low anonymous rate limit
    python3 bear_probe.py npm express 4.21.2 results
    python3 summarize.py results

Python 3 and network access are enough. Supported ecosystems: npm, pypi, go, maven, cargo, nuget. Express takes a few minutes because each dependency needs three requests.

## Two causes of false "no result"

1. **Name casing.** deps.dev lowercases repository names and the Scorecard API is case sensitive. For example `github.com/burntsushi/termcolor` returns 404 and `github.com/BurntSushi/termcolor` returns a score. It also does not follow renames (`gozala/events` is now `browserify/events`). Other applicants have reported this in ossf/wg-bear (#69 and #101), so it is known. The script asks GitHub for the exact name when it gets a 404.
2. **A stale 404.** For some repositories the API answers 404 without a trailing slash and 200 with one. On 14 Dec 2026 `github.com/certifi/python-certifi` did exactly that, and `github.com/jshttp/fresh` returned 200 once a query string was added. This looks like the cached 404 described in ossf/scorecard-webapp#1087. I did not find it mentioned in the wg-bear threads.

In this sample, 15 of the 55 apparent gaps (27%) were not gaps: 12 came back with a score under the exact GitHub name (8 repositories) and 3 with a trailing slash (2 repositories). Counting every 404 as missing data would overstate the problem by about a quarter here.

## Results (run on 14 Dec 2026)

Counts are for dependencies only. `root` is the Scorecard score of the package itself. `<5` counts scored dependencies below 5. `slash` and `name` count results recovered by the trailing-slash retry and by the exact-name retry. `adv` counts dependencies with OSV advisories for the resolved version.

```
package                              root  deps  scored noRes noRepo   <5 slash name  adv
com.google.guava_guava-33.2.1-jre     8.8     6       5     0      1    1     0    0    0
django-5.0.7                          6.8     2       2     0      0    1     0    0    0
eslint-9.8.0                          6.6    88      79     9      0   67     0    1    0
express-4.21.2                        8.9    71      58    13      0   24     1    2    3
flask-3.0.3                           7.1     6       5     1      0    0     0    0    0
github.com_spf13_cobra-v1.8.1         5.4     4       3     0      1    2     0    0    0
jupyterlab-4.2.4                        7    79      69     7      3   20     1    0    0
org.apache.commons_commons-lang3-3.14.0    -     1       0     0      1    0     0    0    0
requests-2.32.3                       7.7     4       4     0      0    0     1    0    0
serde_json-1.0.120                    6.5    40      37     3      0   17     0    2    0
webpack-5.93.0                        6.9    83      76     7      0   55     0    7    0

dependencies: 384, with a Scorecard score: 338, no result: 40, no GitHub repo linked: 6
scored below 5: 187 of 338 (55%)
results that looked missing but were not: 15 of 55 (27.3%)
  recovered with a trailing slash: 3, recovered with the exact GitHub name: 12
```

Express 4.21.2 has a score of 8.9. Of its 71 dependencies, 58 have a score, 24 of those score below 5, and 13 have no result. All 13 are indirect: 13 of 40 indirect dependencies have none, against 0 of 31 direct ones.

## Limits

- Eleven packages is a pilot. It says nothing reliable about an ecosystem.
- Counts are package entries, not unique repositories. Several packages can share one repository.
- A lowercase lookup that succeeds can still return an old record. In this sample, of 280 repositories whose lowercase lookup worked, 15 had a different exact name on GitHub. For 6 of those the exact name returned a newer record (two of them were dated 2022), for 2 the score was different, and none moved across the below-5 line. The script does not re-check lookups that succeeded.
- deps.dev resolves version ranges to the newest versions on the day of the run, so these are today's trees.
- The Go rows use declared `go.mod` requirements, not a resolved graph. Maven rows are few. `no_repo` means deps.dev links no GitHub repository (or one that GitHub does not know), so Scorecard cannot be asked.
- Some Cargo crates did not resolve on deps.dev (for example clap 4.5.9), so they are not in the sample.
- `no_result` means the API returned 404 every way the script tried. It could mean the repository was never scanned, or something else. I did not check each case.
- Scorecard's public API omits the CI-Tests, Contributors and Dependency-Update-Tool checks (see the Scorecard README), so API scores are not the same as a local scan.
- The package-to-repository link comes from deps.dev and can be wrong for some packages.
- An OSV count says a version has advisories. It does not say how severe they are or whether the code is reachable.
- Scorecard measures a repository's practices. It does not measure the quality of its code.

## License

MIT, see LICENSE.
