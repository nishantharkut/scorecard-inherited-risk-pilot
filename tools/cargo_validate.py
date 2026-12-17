"""Check cargo against deps.dev on Cargo trees that deps.dev did resolve.

Takes a seeded random sample of resolved roots from a snapshot, resolves each with the same
cargo method as tools/cargo_lock_fallback.py and compares the (name, version) sets.

Network, needs cargo. Usage:
  python tools/cargo_validate.py data/2026-12-17-cargo-top5000 150 > reports/cargo-validate-2026-12-17.txt
"""

import random
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cargo_lock_fallback import WORKERS, resolve

from bear_pilot.io import NodeRow, SampleRow, read_rows


def main(snapshot: Path, size: int, seed: int = 2027) -> None:
    trees: dict[str, set[tuple[str, str]]] = defaultdict(set)
    versions: dict[str, str] = {}
    for node in read_rows(snapshot / "nodes.csv", NodeRow):
        if node.relation == "SELF":
            versions[node.root] = node.version
        else:
            trees[node.root].add((node.name, node.version))
    roots = sorted(versions)
    sample = random.Random(seed).sample(roots, min(size, len(roots)))
    rows = [SampleRow("cargo", name, versions[name]) for name in sample]
    same = names_same = failed = 0
    only_cargo, only_depsdev = [], []
    with ThreadPoolExecutor(WORKERS) as pool:
        for row, result in pool.map(resolve, rows):
            if isinstance(result, str) or not result:
                failed += 1
                continue
            cargo = {
                (name, version)
                for relation, name, version in result
                if relation != "SELF"
            }
            depsdev = trees[row.name]
            same += cargo == depsdev
            names_same += {n for n, _ in cargo} == {n for n, _ in depsdev}
            only_cargo.append(len(cargo - depsdev))
            only_depsdev.append(len(depsdev - cargo))
    done = len(rows) - failed
    print(
        f"{len(rows)} resolved Cargo roots sampled (seed {seed}), cargo resolved {done}, {failed} failed.\n"
        f"Identical package and version sets: {same} of {done}. Identical package names: {names_same} of {done}.\n"
        f"Packages only in cargo: median {median(only_cargo):.0f}, maximum {max(only_cargo)}. "
        f"Packages only in deps.dev: median {median(only_depsdev):.0f}, maximum {max(only_depsdev)}."
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]))
