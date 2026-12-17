"""Rerun the main median with the stale scores from tools/stale_recheck.py corrected.

A newer result under the canonical name replaces the old score. A repository that no
longer exists on GitHub is counted as having no score. Offline.

Usage: python tools/stale_impact.py reports/stale-recheck-2026-12-17.csv data/2026-12-17-npm-pypi-top5000 data/2026-12-17-cargo-top5000
"""

import csv
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.analysis.risk import low_shares
from bear_pilot.analysis.study import ROOT_GROUPS, Study

MINIMUM = 10


def corrections(path: Path) -> dict[str, dict[str, str]]:
    with path.open(newline="") as handle:
        return {row["repo"]: row for row in csv.DictReader(handle)}


def apply(study: Study, fixes: dict[str, dict[str, str]]) -> tuple[int, int]:
    fresher = gone = 0
    for repo, record in study.repos.items():
        fix = fixes.get(repo)
        if not fix or not record.status.startswith("scored"):
            continue
        if fix["canonical_status"] == "scored" and fix["new_date"] > fix["old_date"]:
            record.score = float(fix["new_score"])
            fresher += 1
        elif fix["canonical_status"] == "repository_gone":
            record.status, record.score = "no_result", None
            gone += 1
    return fresher, gone


def medians(study: Study) -> dict[str, tuple[int, float]]:
    shares = low_shares(study, MINIMUM)
    return {
        ecosystem: (len(values), statistics.median(values))
        for (ecosystem, group), values in sorted(shares.items())
        if group == ROOT_GROUPS[0]
    }


def main(recheck: Path, folders: list[Path]) -> None:
    fixes = corrections(recheck)
    print(
        f"Median share of dependency repositories below 5, roots with {ROOT_GROUPS[0]} "
        f"and {MINIMUM} or more scored dependency repositories, before and after correcting stale scores"
    )
    for folder in folders:
        study = Study.load(folder)
        before = medians(study)
        fresher, gone = apply(study, fixes)
        after = medians(study)
        print(
            f"{folder.name}: {fresher} scores replaced by a newer result, {gone} repositories gone from GitHub"
        )
        for ecosystem, (roots, value) in before.items():
            new_roots, new_value = after.get(ecosystem, (0, float("nan")))
            print(
                f"  {ecosystem}: {100 * value:.0f}% of {roots} roots before, {100 * new_value:.0f}% of {new_roots} after"
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]])
