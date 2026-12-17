"""Compare lockfile and Syft dependency sets with the deps.dev trees for the same root versions.

For each root of a GUAC run folder (data/2026-12-17-guac), take the package set from its Syft
SBOM and the package set from the snapshot's deps.dev tree, map both to repositories with the
snapshot's package links and give each the Scorecard API score from the snapshot. Offline.

Usage: python tools/tree_compare.py data/2026-12-17-guac data/2026-12-17-npm-pypi-top5000
"""

import json
import re
import sys
from pathlib import Path
from statistics import median
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.analysis.package_repos import package_name, release_repositories
from bear_pilot.analysis.study import LOW, Study
from bear_pilot.stats import bootstrap_median

WRAPPER = "bear-root"


def sbom_packages(path: Path, ecosystem: str) -> set[tuple[str, str]]:
    found = set()
    for component in json.loads(path.read_text()).get("components", []):
        purl = component.get("purl", "")
        if component.get("type") != "library" or not purl.startswith(
            f"pkg:{ecosystem}/"
        ):
            continue
        name, _, version = (
            purl.removeprefix(f"pkg:{ecosystem}/").split("?")[0].rpartition("@")
        )
        found.add((package_name(ecosystem, unquote(name)), unquote(version)))
    return found


def weak_share(repos: set[str], own: str, study: Study) -> float | None:
    scores = [
        score for repo in repos - {own} if (score := study.score(repo)) is not None
    ]
    return sum(score < LOW for score in scores) / len(scores) if scores else None


def main(run: Path, snapshot: Path) -> None:
    study = Study.load(snapshot)
    repo_of = release_repositories(study.nodes)
    rows = []
    for line in (run / "roots.tsv").read_text().splitlines():
        ecosystem, name, version, own = line.split("\t")
        slug = f"{ecosystem}-{re.sub(r'[^A-Za-z0-9._-]', '_', name)}"
        root = package_name(ecosystem, name)
        lock = {
            p
            for p in sbom_packages(run / "sbom" / f"{slug}.cdx.json", ecosystem)
            if p[0] not in (WRAPPER, root)
        }
        snapshot_tree = study.trees[ecosystem, name]
        if not any(
            n.relation == "SELF" and n.version == version for n in snapshot_tree
        ):
            raise ValueError(f"Snapshot has no tree for {ecosystem}/{name}@{version}")
        dependencies = [
            node
            for node in snapshot_tree
            if node.relation != "SELF" and package_name(ecosystem, node.name) != root
        ]
        tree = {(package_name(ecosystem, n.name), n.version) for n in dependencies}
        lock_repos = [
            repo
            for dep, release in lock
            if (repo := repo_of.get((ecosystem, dep, release)))
        ]
        lock_share = weak_share(set(lock_repos), own, study)
        tree_share = weak_share({n.repo for n in dependencies if n.repo}, own, study)
        rows.append(
            (
                ecosystem,
                name,
                version,
                lock,
                tree,
                lock_share,
                tree_share,
                len(lock_repos),
            )
        )
    print(
        "ecosystem\tname\tversion\tlockfile_packages\tdepsdev_packages\tonly_lockfile\tonly_depsdev\t"
        "lockfile_weak_share\tdepsdev_weak_share\tlockfile_packages_with_release_repo"
    )
    for ecosystem, name, version, lock, tree, a, b, linked in rows:
        fmt = lambda x: "" if x is None else f"{x:.2f}"
        lock_names, tree_names = {p[0] for p in lock}, {p[0] for p in tree}
        print(
            f"{ecosystem}\t{name}\t{version}\t{len(lock)}\t{len(tree)}\t"
            f"{len(lock_names - tree_names)}\t{len(tree_names - lock_names)}\t{fmt(a)}\t{fmt(b)}\t{linked}"
        )
    for ecosystem in ("npm", "pypi"):
        group = [
            r
            for r in rows
            if r[0] == ecosystem and r[5] is not None and r[6] is not None
        ]
        lock_values, tree_values = [r[5] for r in group], [r[6] for r in group]
        lo_l, hi_l = bootstrap_median(lock_values)
        lo_t, hi_t = bootstrap_median(tree_values)
        differ = sum({p[0] for p in r[3]} != {p[0] for p in r[4]} for r in group)
        moved = sum(abs(r[5] - r[6]) > 0.1 for r in group)
        print(
            f"{ecosystem} {len(group)} roots. Median weak share: lockfile and Syft {100 * median(lock_values):.0f}% "
            f"[{100 * lo_l:.0f} to {100 * hi_l:.0f}], deps.dev {100 * median(tree_values):.0f}% "
            f"[{100 * lo_t:.0f} to {100 * hi_t:.0f}]. Package names differ for {differ} roots. "
            f"The share moves by more than 10 points for {moved}. "
            f"Exact release links for {sum(r[7] for r in group)} of {sum(len(r[3]) for r in group)} lockfile package occurrences."
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
