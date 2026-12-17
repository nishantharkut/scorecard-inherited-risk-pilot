"""Record why deps.dev returned no dependency graph for each failed tree.

For every row of failed_trees.csv this asks deps.dev for the version's graph and its
publish date, and writes the error deps.dev gives. Network, standard library only.

Usage: python tools/failed_tree_reasons.py data/2026-12-17-cargo-top5000 > reports/failed-tree-reasons.csv
"""

import csv
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.http import fetch_json

API = "https://api.deps.dev/v3/systems/{system}/packages/{name}/versions/{version}"
FIELDS = [
    "ecosystem",
    "name",
    "version",
    "published",
    "graph_status",
    "reason",
    "error",
]


def reason(error: str) -> str:
    if not error:
        return ""
    if "no candidates found" in error:
        return "dependency version not found"
    return re.sub(r"[^a-z ]", "", error.lower().split(":")[-1]).strip()[:40] or "other"


def check(row: dict[str, str]) -> dict[str, str]:
    url = API.format(
        system=row["ecosystem"],
        name=quote(row["name"], safe=""),
        version=quote(row["version"], safe=""),
    )
    code, version = fetch_json(url, retries=2)
    published = (version or {}).get("publishedAt", "")[:10]
    code, graph = fetch_json(url + ":dependencies", retries=2)
    error = (graph or {}).get("error", "") if code == 200 else f"http {code}"
    nodes = len((graph or {}).get("nodes", []))
    status = "graph" if nodes else "no graph"
    return {
        "ecosystem": row["ecosystem"],
        "name": row["name"],
        "version": row["version"],
        "published": published,
        "graph_status": status,
        "reason": reason(error),
        "error": error,
    }


def main(folder: Path) -> None:
    with (folder / "failed_trees.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    writer = csv.DictWriter(sys.stdout, FIELDS)
    writer.writeheader()
    with ThreadPoolExecutor(16) as pool:
        for result in pool.map(check, rows):
            writer.writerow(result)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
