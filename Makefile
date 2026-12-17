PYTHON ?= python3
PILOT = PYTHONPATH=src $(PYTHON) -m bear_pilot

.PHONY: test lint reproduce live site

test:
	$(PYTHON) -m pytest -q

lint:
	$(PYTHON) -m ruff check .

reports:
	mkdir -p reports

reproduce: | reports
	$(PILOT) analyze data/2026-12-14-npm-pypi > reports/analyze-npm-pypi.txt
	$(PILOT) analyze data/2026-12-14-cargo-maven-go > reports/analyze-cargo-maven-go.txt
	$(PILOT) summarize data/2026-12-14-express-pilot > reports/summarize-express-pilot.txt
	$(PILOT) analyze data/2026-12-17-npm-pypi-top5000 > reports/analyze-npm-pypi-top5000.txt
	$(PILOT) analyze data/2026-12-17-cargo-top5000 > reports/analyze-cargo-top5000.txt
	$(PILOT) analyze data/2026-12-17-cargo-top5000-lock > reports/analyze-cargo-top5000-lock.txt
	$(PYTHON) tools/guac_compare.py data/2026-12-16-guac data/2026-12-14-npm-pypi > reports/guac-question-2-2026-12-16.txt
	$(PYTHON) tools/sbom_lock_check.py data/2026-12-16-guac > reports/sbom-lock-check-2026-12-16.txt
	$(PYTHON) tools/guac_compare.py data/2026-12-17-guac data/2026-12-17-npm-pypi-top5000 > reports/guac-question-2-2026-12-17.txt
	$(PYTHON) tools/sbom_lock_check.py data/2026-12-17-guac > reports/sbom-lock-check-2026-12-17.txt
	$(PYTHON) tools/tree_compare.py data/2026-12-17-guac data/2026-12-17-npm-pypi-top5000 > reports/tree-compare-2026-12-17.txt
	$(PYTHON) tools/stale_impact.py reports/stale-recheck-2026-12-17.csv data/2026-12-17-npm-pypi-top5000 data/2026-12-17-cargo-top5000-lock > reports/stale-impact-2026-12-17.txt

live: | reports ## network checks, results land in reports/
	$(PYTHON) tools/slash_recheck.py data/*/repos.csv > reports/scorecard-slash-recheck.csv
	$(PYTHON) tools/depsdev_cutoff.py data/*/sample.csv > reports/depsdev-cutoff.csv
	$(PYTHON) tools/cdn_staleness.py 400 2027 data/*/repos.csv > reports/scorecard-cdn-staleness.csv
	$(PYTHON) tools/stale_recheck.py data/*/repos.csv > reports/stale-recheck.csv
	$(PYTHON) tools/lock_fallback.py reports/depsdev-cutoff.csv data/2026-12-14-npm-pypi .lock-work > reports/lock-fallback.csv

site:             ## web explorer, built into web/dist
	$(PYTHON) tools/site_data.py web/public/data
	cd web && npm ci && npm run typecheck && npm run build
