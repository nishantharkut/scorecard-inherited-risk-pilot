# Syft to GUAC run, 17 December 2026

113 roots: the npm (47) and PyPI (66) projects that score 7 or more in the 17 December top-5,000 snapshot and have at least 10 scored dependency repositories. One package per project, the one with the largest tree. `roots.tsv` lists them. `roots-failed.tsv` lists the 10 PyPI roots that could not be locked (anndata, homeassistant, plugwise, rasa need a newer or older Python, and aioshelly, docker-compose, elementary-data, kfp, tf-models-official and tfx need packages that only have source builds).

Made by `python tools/guac_run.py data/2026-12-17-npm-pypi-top5000 data/2026-12-17-guac BIN_DIR 18999`:

1. Resolve: `npm install --package-lock-only --ignore-scripts` (npm 11.19.1) or `uv lock --no-build --python 3.12` (uv 0.13.7). See `locks/`.
2. SBOM: Syft 1.57.2, `-o cyclonedx-json@1.6` with `--source-name bear-root --source-version 0.0.0`. See `sbom/`.
3. Load: GUAC 1.1.0, keyvalue backend, `guacone collect files sbom --add-depsdev-on-ingest --add-vuln-on-ingest`. All 113 documents loaded.
4. Export through GraphQL: `scorecards.json`, `hassource.json`, `vulns.json`.

`python tools/guac_compare.py data/2026-12-17-guac data/2026-12-17-npm-pypi-top5000` rebuilds `reports/guac-question-2-2026-12-17.txt` offline.

Limits. GUAC takes its Scorecard results from deps.dev, and every one is dated 2026-08-24. The roots were chosen by their API scores, so some score below 7 in GUAC. A second run by a separate process on 17 December selected tb-nightly instead of tensorboard for one root and gave the same npm medians and PyPI medians within two points.
