"""Compare npm and uv lockfile dependency names with a deps.dev snapshot.

For every sampled npm and PyPI package whose default release has no deps.dev graph
(reports/depsdev-cutoff-*.csv), resolve that release with npm --package-lock-only or
uv lock, and compare the dependency names with the deps.dev tree of the release in the
14 December snapshot. Related to ossf/wg-bear#44.

Usage: python tools/lock_fallback.py CUTOFF_CSV SNAPSHOT_FOLDER WORK_FOLDER > out.csv
Needs npm and uv on PATH. Runs package managers with scripts and builds disabled.
"""

import concurrent.futures as cf
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

from lockfiles import npm_packages, pypi_name, uv_packages

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.io import NodeRow, read_rows

CUTOFF = "2026-12-14"
TIMEOUT = 240


def norm(ecosystem, name):
    return pypi_name(name) if ecosystem == "pypi" else name.lower()


def lock(folder, command, lockfile):
    """Run a lockfile command and return the lockfile text, or None and the error."""
    run = subprocess.run(
        command,
        check=False,
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
    )
    path = folder / lockfile
    if run.returncode != 0 or not path.exists():
        error = (run.stderr or run.stdout).strip().splitlines()[-1:]
        return None, error or [f"{command[0]} failed"]
    return path.read_text(), []


def resolve_npm(folder, name, version):
    (folder / "package.json").write_text(
        json.dumps(
            {
                "name": "bear-root",
                "version": "0.0.0",
                "private": True,
                "dependencies": {name: version},
            }
        )
    )
    text, error = lock(
        folder,
        [
            "npm",
            "install",
            "--package-lock-only",
            "--ignore-scripts",
            "--no-audit",
            "--no-fund",
            "--loglevel=error",
        ],
        "package-lock.json",
    )
    if text is None:
        return None, error
    names = {package for package, _, dev in npm_packages(text) if not dev} - {name}
    return {norm("npm", n) for n in names}, []


def resolve_pypi(folder, name, version):
    (folder / "pyproject.toml").write_text(
        "[project]\n"
        'name = "bear-root"\n'
        'version = "0.0.0"\n'
        'requires-python = ">=3.12"\n'
        f'dependencies = ["{name}=={version}"]\n'
    )
    text, error = lock(
        folder,
        ["uv", "lock", "--no-build", "--quiet", "--python", "3.12"],
        "uv.lock",
    )
    if text is None:
        return None, error
    return {package for package, _ in uv_packages(text)} - {
        "bear-root",
        norm("pypi", name),
    }, []


def snapshot_trees(folder):
    """Return dependency names and the root version for each tree in a snapshot."""
    trees, versions = {}, {}
    for row in read_rows(folder / "nodes.csv", NodeRow):
        if row.relation == "SELF":
            versions[row.root_key] = row.version
        else:
            trees.setdefault(row.root_key, set()).add(norm(row.ecosystem, row.name))
    return trees, versions


def main(cutoff_csv, snapshot, work):
    trees, versions = snapshot_trees(Path(snapshot))
    with open(cutoff_csv, newline="") as handle:
        targets = [
            r
            for r in csv.DictReader(handle)
            if r["ecosystem"] in ("npm", "pypi")
            and r["published"] >= CUTOFF
            and r["graph"] != "ok"
        ]

    def one(row):
        eco, name, version = row["ecosystem"], row["name"], row["default"]
        folder = Path(work) / f"{eco}-{re.sub(r'[^A-Za-z0-9._-]', '_', name)}"
        folder.mkdir(parents=True, exist_ok=True)
        try:
            resolver = resolve_npm if eco == "npm" else resolve_pypi
            resolved, error = resolver(folder, name, version)
        except subprocess.TimeoutExpired:
            resolved, error = None, ["timeout"]
        old = trees.get((eco, name), set())
        out = {
            "ecosystem": eco,
            "name": name,
            "new_version": version,
            "old_version": versions.get((eco, name), ""),
            "old_deps": len(old),
            "resolved": resolved is not None,
            "new_deps": len(resolved) if resolved is not None else "",
            "jaccard": "",
            "error": " ".join(error)[:160],
        }
        if resolved is not None:
            union = resolved | old
            out["jaccard"] = (
                f"{len(resolved & old) / len(union):.2f}" if union else "1.00"
            )
        return out

    with cf.ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(one, targets))
    writer = csv.DictWriter(sys.stdout, list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main(*sys.argv[1:4])
