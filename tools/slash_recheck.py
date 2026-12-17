"""Print the plain and trailing-slash Scorecard status of repositories scored via a slash.

Standard library only. Usage: python tools/slash_recheck.py data/*/repos.csv
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.http import fetch_json
from bear_pilot.scorecard import BASE


def status(url: str) -> tuple[int, str]:
    code, data = fetch_json(url, timeout=30, retries=1)
    return code, (data or {}).get("date", "")


def main(paths):
    repos = []
    for path in paths:
        with open(path, newline="") as handle:
            repos += [
                r["repo"]
                for r in csv.DictReader(handle)
                if r["status"] == "scored_via_slash"
            ]
    writer = csv.writer(sys.stdout)
    writer.writerow(["repo", "plain", "slash", "slash_scan_date"])
    for repo in repos:
        plain, _ = status(BASE + repo)
        slash, date = status(BASE + repo + "/")
        writer.writerow([repo, plain, slash, date[:10]])


if __name__ == "__main__":
    main(sys.argv[1:])
