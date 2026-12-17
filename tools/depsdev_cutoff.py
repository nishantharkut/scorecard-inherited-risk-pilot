"""Write each sampled package's default release, publish date and deps.dev graph status to CSV.

deps.dev stopped computing new dependency graphs on 2026-12-14 (google/deps.dev#427).
Usage: python tools/depsdev_cutoff.py data/*/sample.csv > out.csv
"""

import concurrent.futures as cf
import csv
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.depsdev import package_url, version_url
from bear_pilot.http import fetch_json

SYSTEMS = {"npm", "pypi", "cargo", "maven"}


def get(url):
    """Return the HTTP status and JSON, with one attempt."""
    return fetch_json(url, timeout=60, retries=1)


def check(row):
    system = row["ecosystem"]
    name = row["name"].replace("/", ":", 1) if system == "maven" else row["name"]
    status, package = get(package_url(system, name))
    default = next(
        (v for v in (package or {}).get("versions", []) if v.get("isDefault")), None
    )
    if default is None:
        return {**row, "default": "", "published": "", "graph": f"package {status}"}
    version = default["versionKey"]["version"]
    published = default.get("publishedAt", "")
    status, graph = get(
        f"{version_url(system, name, quote(version, safe=''))}:dependencies"
    )
    nodes = len((graph or {}).get("nodes", []))
    return {
        **row,
        "default": version,
        "published": published[:10],
        "graph": "ok" if nodes else f"none ({status})",
    }


def main(paths):
    rows = []
    for path in paths:
        with open(path, newline="") as handle:
            rows += [r for r in csv.DictReader(handle) if r["ecosystem"] in SYSTEMS]
    with cf.ThreadPoolExecutor(16) as pool:
        results = list(pool.map(check, rows))
    writer = csv.DictWriter(
        sys.stdout,
        ["ecosystem", "name", "default", "published", "graph"],
        extrasaction="ignore",
    )
    writer.writeheader()
    writer.writerows(results)


if __name__ == "__main__":
    main(sys.argv[1:])
