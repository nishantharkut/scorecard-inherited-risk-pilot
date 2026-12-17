"""Recheck old Scorecard results under the repository's canonical GitHub name.

The API is case-sensitive. A lowercased name can return an old scan with status 200
instead of a 404, so the 404 retry never runs (see ossf/scorecard-webapp#788).
For every scored repository whose scan predates CUTOFF, this asks GitHub for the
canonical name and fetches that name's result.

Usage: GITHUB_TOKEN=... python tools/stale_recheck.py data/*/repos.csv > reports/stale-recheck.csv
"""

import csv
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.http import fetch_json
from bear_pilot.scorecard import BASE

CUTOFF = "2026-06-14"
FIELDS = [
    "repo",
    "old_score",
    "old_date",
    "canonical",
    "canonical_status",
    "new_score",
    "new_date",
]


def canonical_name(repo: str) -> tuple[int, str | None]:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    path = repo.removeprefix("github.com/")
    code, data = fetch_json(
        f"https://api.github.com/repos/{path}", headers=headers, retries=2
    )
    return code, ("github.com/" + data["full_name"] if code == 200 and data else None)


def recheck(row: dict[str, str]) -> dict[str, str]:
    out = {
        "repo": row["repo"],
        "old_score": row["score"],
        "old_date": row["scorecard_date"][:10],
    }
    github_code, canonical = canonical_name(row["repo"])
    out["canonical"] = canonical or ""
    if github_code == 404:
        return {**out, "canonical_status": "repository_gone"}
    if not canonical:
        return {**out, "canonical_status": f"github_http_{github_code}"}
    if canonical == row["repo"]:
        return {**out, "canonical_status": "same_name"}
    code, data = fetch_json(BASE + canonical, retries=1)
    if code == 404:
        code, data = fetch_json(BASE + canonical + "/", retries=1)
    if code != 200 or not data or data.get("score") is None:
        return {**out, "canonical_status": f"http_{code}"}
    return {
        **out,
        "canonical_status": "scored",
        "new_score": str(data["score"]),
        "new_date": data.get("date", "")[:10],
    }


def main(paths: list[str]) -> None:
    old = {}
    for path in paths:
        with open(path, newline="") as handle:
            for row in csv.DictReader(handle):
                date = row["scorecard_date"][:10]
                if row["status"].startswith("scored") and date and date < CUTOFF:
                    old[row["repo"]] = row
    writer = csv.DictWriter(sys.stdout, FIELDS)
    writer.writeheader()
    with ThreadPoolExecutor(8) as pool:
        for result in pool.map(recheck, sorted(old.values(), key=lambda r: r["repo"])):
            writer.writerow(result)


if __name__ == "__main__":
    main(sys.argv[1:])
