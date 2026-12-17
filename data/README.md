# Data snapshots

Every directory is one collection run. `MANIFEST.sha256` lists the SHA-256 of each file, and `python tools/manifest.py check` verifies it (the test suite does too). Scorecard scan dates refer to the scans themselves and can precede collection.

- [`2026-12-14-npm-pypi/`](2026-12-14-npm-pypi/) samples the top 500 packages per ranking by downloads and by dependent repositories (14 December).
- [`2026-12-14-cargo-maven-go/`](2026-12-14-cargo-maven-go/) samples the top 150 packages per ranking. Cargo has both rankings. Maven and Go have dependent-repository rankings only (14 December).
- [`2026-12-14-express-pilot/`](2026-12-14-express-pilot/) contains the Express probe and ten other single-package probes (14 December).
- [`2026-12-17-npm-pypi-top5000/`](2026-12-17-npm-pypi-top5000/) and [`2026-12-17-cargo-top5000/`](2026-12-17-cargo-top5000/) sample the top 5,000 packages per ranking by downloads and by dependent repositories. They were collected on 17 December between 01:14 and 01:43 IST with the `sample` and `collect` commands (16 collection workers). `run.log` in each folder records the tree counts. These two folders are the main dataset.
- [`2026-12-17-cargo-top5000-lock/`](2026-12-17-cargo-top5000-lock/) is the Cargo snapshot above plus 2,554 of its 2,586 failed trees, resolved with `cargo generate-lockfile` by `tools/cargo_lock_fallback.py` (cargo 1.93.1). `run.log` records the counts. `nodes.csv` and `repos.csv` hold both sources, `failed_trees.csv` the 32 trees that cargo could not resolve either. Cargo lists the package versions it picks today, so its sets differ from deps.dev for some roots (`reports/cargo-validate-2026-12-17.txt`).
- [`2026-12-17-guac/`](2026-12-17-guac/) is the wide Syft and GUAC run: 113 well scored npm and PyPI roots, with lockfiles, SBOMs and GUAC exports. `roots-failed.tsv` lists the 10 roots that could not be locked.
- [`2026-12-16-guac/`](2026-12-16-guac/) holds the 24-root Syft and GUAC run: `locks/` (the lockfiles), `sbom/` (Syft 1.57.2 CycloneDX 1.6 output), `scorecards.json`, `hassource.json` and `vulns.json` (GraphQL exports from GUAC 1.1.0) and `roots.tsv`. Its own `README.md` gives the commands.

Version strings: `sample.csv` holds the version ecosyste.ms reported at sampling and `nodes.csv` the version deps.dev resolved, so they can differ in form (for example `26.4` and `26.4.0` for 588 PyPI roots). Within a snapshot, join the sampled root to its tree by ecosystem and root name. When linking a dependency from a separate lockfile to a repository in the snapshot, match ecosystem, normalized package name and the recorded release string. Skip missing or conflicting release links. Equivalent spellings may be unmatched. The saved GUAC exports contain package-level source links without release strings.

`schema.json` defines every column of the study CSVs (type, whether it may be empty, allowed values, key). It is generated from the row classes by `python tools/data_schema.py write`, and the tests check every CSV in every folder against it.

Sources and terms: package rankings come from ecosyste.ms, dependency trees and repository links from deps.dev, scores from the public OpenSSF Scorecard API and advisories from OSV. The CSVs are derived facts about public repositories. The pipeline code is MIT licensed. Check each source's terms before redistributing raw responses.

## Study files

`sample.csv` contains one row per sampled package. `failed_trees.csv` uses the same columns for packages whose dependency tree was unavailable.

| Column | Meaning |
|---|---|
| `ecosystem` | Package registry ecosystem. |
| `name` | Root package name as returned by ecosyste.ms. |
| `version` | Root package version selected at sampling. |
| `rank_downloads` | One-based download rank, blank when absent from that list. |
| `rank_dependents` | One-based dependent-repository rank, blank when absent from that list. |

`nodes.csv` has one row per node in each collected root tree. Go nodes come from declared requirements.

| Column | Meaning |
|---|---|
| `root` | Sampled package whose tree contains the node. |
| `ecosystem` | Registry ecosystem of the root and node. |
| `relation` | `SELF` for the root, `DIRECT` or `INDIRECT` for dependencies. |
| `name` | Package name of the node. |
| `version` | Exact version from deps.dev, or declared minimum version for Go. |
| `repo` | First GitHub project linked by deps.dev, blank when absent. |
| `osv_advisories` | Count returned by OSV for the exact version. Zero means the query returned no advisories. Blank indicates a failed lookup. |

`repos.csv` holds one Scorecard lookup per distinct linked repository.

| Column | Meaning |
|---|---|
| `repo` | Repository identifier from deps.dev, in `github.com/owner/repo` form. |
| `status` | Scorecard lookup outcome described below. |
| `score` | Aggregate Scorecard score on a 0 to 10 scale, blank when unavailable. |
| `scorecard_date` | Reported scan date or timestamp, blank when unavailable. |
| `scorecard_version` | Version used for the scan, blank when unavailable. |
| `checks_json` | JSON object mapping check names to scores. A score of `-1` means the check did not apply. An empty object indicates no check results returned. |

`run.log` is the original collection log with package, tree and lookup counts. `analysis.txt` is the historical report shipped with each snapshot. For the current analysis use the [reproduced reports](../reports/).

## Single-package probes

Each probe CSV records one root package version and its dependency nodes.

| Column | Meaning |
|---|---|
| `package` | Package name of the node. |
| `version`, `relation`, `repo`, `osv_advisories` | As in `nodes.csv`. |
| `scorecard_status` | Scorecard lookup outcome described below. |
| `score`, `scorecard_date`, `scorecard_version` | As in `repos.csv`. |

Each matching `.txt` file records the original probe's lookup progress and summary.

## Scorecard statuses

| Status | Meaning |
|---|---|
| `scored` | The initial lookup supplied a score. |
| `scored_via_slash` | A retry with a trailing slash supplied a score. |
| `scored_via_canonical_name` | A retry with GitHub's exact repository name supplied a score. |
| `no_result` | The Scorecard endpoint still returned 404 after the available retries. |
| `no_repo` | deps.dev linked no GitHub repository or GitHub returned 404 for the link. |
| `error` | A lookup failed after retries or the response lacked a score. |

## Collection and offline reproduction

The saved snapshots are the inputs to `make reproduce`. A fresh collection uses live services and may resolve different releases, repository links and scores. Use a new output directory for those runs.

| Snapshot | How it was collected | What was recorded |
| --- | --- | --- |
| 14 Dec Express pilot | `python -m bear_pilot probe ECOSYSTEM NAME VERSION OUTPUT` for each package | Filenames give the versions. Each probe has a CSV and a text log. The historical Python version and exact invocation were not recorded alongside the data. |
| 14 Dec npm/PyPI and Cargo/Maven/Go | `sample` at 500 and 150 packages per ranking respectively, followed by `collect` | Each `run.log` gives collection counts. The precise start time, Python version and worker settings are unavailable in those logs. |
| 17 Dec top-5,000 | `sample OUTPUT 5000 npm pypi` and `sample OUTPUT 5000 cargo`, then `collect SAMPLE OUTPUT --workers 16` | The tables show 14,011 resolved npm/PyPI trees and 4,222 Cargo trees before fallback. The run logs give the time windows in IST. The historical Python version is unavailable in those logs. |
| 17 Dec Cargo fallback | `python tools/cargo_lock_fallback.py INPUT OUTPUT` with Cargo 1.93.1 | The input is the 17 Dec Cargo snapshot. The fallback adds 2,554 resolved trees. The command and validation notes are in [the fallback tool](../tools/cargo_lock_fallback.py) and [comparison report](../reports/cargo-validate-2026-12-17.txt). |
| 16 and 17 Dec Syft/GUAC | npm 11.19.1 or uv 0.13.7 with Python 3.12, Syft 1.57.2, GUAC 1.1.0 | Each run has its own README with the sequence and flags, plus lockfiles, SBOMs and GraphQL exports. |

The table gives equivalent CLI forms where historical shell commands are unavailable. The [manifest](MANIFEST.sha256) records file contents. The `scorecard_date` and `scorecard_version` columns record the upstream scan, which is separate from the collection date.
