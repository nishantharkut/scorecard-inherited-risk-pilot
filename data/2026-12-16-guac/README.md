# Syft to GUAC run, 16 December 2026

24 roots: the npm and PyPI projects that score 7 or more in the 14 December snapshot and have at least 10 scored dependency repositories. One package per project, the one with the largest tree, at the version in that snapshot.

1. Resolve: `npm install --package-lock-only --ignore-scripts` (npm 11.19.1) or `uv lock --no-build` (uv 0.13.7, Python 3.12, Linux x86_64). See `locks/`.
2. SBOM: Syft 1.57.2, `-o cyclonedx-json@1.6`, with `--source-name` and `--source-version`.
3. Load: GUAC 1.1.0, keyvalue backend, `guacone collect files sbom --add-depsdev-on-ingest --add-vuln-on-ingest`.
4. Export through GraphQL: `scorecards.json`, `hassource.json`, `vulns.json`.

Without `--source-name`, Syft recorded the folder name with a trailing slash, GUAC loaded 0 of 24 files ("purl is missing name") and `guacone` still exited 0. Check the "completed ingesting N of N" line, not the exit code.

Limits. The roots were chosen because the Scorecard API puts them at 7 or more, so some would fall below 7 in any second measurement. npm lockfiles include peer dependencies that deps.dev leaves out (`@typescript-eslint/eslint-plugin` gains most). API scores are from 14 December, GUAC's scores are all dated 24 August.
