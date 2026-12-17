"""Resolve the Cargo trees that deps.dev could not, with cargo itself, and add them to a snapshot.

For each row of failed_trees.csv the tool writes a one-dependency Cargo project pinned to the
sampled version, runs `cargo generate-lockfile` and reads the resolved set from Cargo.lock.
It then adds repository links, Scorecard results and OSV counts for package versions the
snapshot does not know yet, using the same code as `bear_pilot collect`.

Network, needs cargo. Usage:
  python tools/cargo_lock_fallback.py data/2026-12-17-cargo-top5000 data/2026-12-17-cargo-top5000-lock
"""

import itertools
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import tomllib
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.depsdev import repository
from bear_pilot.http import fetch_json
from bear_pilot.io import NodeRow, RepoRow, SampleRow, read_rows, write_rows
from bear_pilot.osv import batch_counts
from bear_pilot.scorecard import scorecard

PROJECT = """[package]
name = "bear-probe"
version = "0.0.0"
edition = "2021"

[dependencies]
{name} = "={version}"
"""
WORKERS = 16
TIMEOUT = 180


def parse_lock(text: str, target: str, version: str) -> list[tuple[str, str, str]]:
    """Return (relation, name, version) for the target crate and everything it depends on."""
    packages = tomllib.loads(text).get("package", [])
    by_name: dict[str, list[dict]] = {}
    for package in packages:
        by_name.setdefault(package["name"], []).append(package)

    def find(reference: str) -> dict | None:
        name, _, rest = reference.partition(" ")
        candidates = by_name.get(name, [])
        wanted = rest.split(" ")[0] if rest else None
        for package in candidates:
            if wanted is None or package["version"] == wanted:
                return package
        return candidates[0] if candidates else None

    root = next((p for p in by_name.get(target, []) if p["version"] == version), None)
    if root is None:
        return []
    out = [("SELF", target, version)]
    seen = {(target, version)}
    queue = deque((dep, "DIRECT") for dep in root.get("dependencies", []))
    while queue:
        reference, relation = queue.popleft()
        package = find(reference)
        if package is None or "source" not in package:
            continue
        key = (package["name"], package["version"])
        if key in seen:
            continue
        seen.add(key)
        out.append((relation, *key))
        queue.extend((dep, "INDIRECT") for dep in package.get("dependencies", []))
    return out


_HOMES = threading.local()
_HOME_COUNTER = itertools.count()


def cargo_home() -> Path:
    """One Cargo home per worker thread, so workers do not wait on each other's package-cache lock."""
    if not hasattr(_HOMES, "path"):
        _HOMES.path = (
            Path.home() / ".cache/openssf-lab" / f"cargo-home-{next(_HOME_COUNTER)}"
        )
    return _HOMES.path


def resolve(row: SampleRow) -> tuple[SampleRow, list[tuple[str, str, str]] | str]:
    folder = Path(
        tempfile.mkdtemp(prefix="cargo-lock-", dir=Path.home() / ".cache/openssf-lab")
    )
    try:
        (folder / "src").mkdir()
        (folder / "src/lib.rs").touch()
        (folder / "Cargo.toml").write_text(
            PROJECT.format(name=row.name, version=row.version)
        )
        run = subprocess.run(
            ["cargo", "generate-lockfile"],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            check=False,
            env={**os.environ, "CARGO_HOME": str(cargo_home())},
        )
        if run.returncode != 0:
            return row, (run.stderr.strip().splitlines() or ["cargo failed"])[-1][:120]
        return row, parse_lock(
            (folder / "Cargo.lock").read_text(), row.name, row.version
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return row, type(error).__name__
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def main(source: Path, target: Path) -> None:
    if shutil.which("cargo") is None:
        raise SystemExit("cargo is not installed")
    target.mkdir(parents=True, exist_ok=True)
    for name in ("sample.csv", "nodes.csv", "repos.csv", "failed_trees.csv", "run.log"):
        shutil.copy(source / name, target / name)
    failed = read_rows(source / "failed_trees.csv", SampleRow)
    nodes = read_rows(source / "nodes.csv", NodeRow)
    repos = {row.repo: row for row in read_rows(source / "repos.csv", RepoRow)}
    known = {node.package_key: node for node in nodes}

    resolved, still_failed, reasons = [], [], {}
    with ThreadPoolExecutor(WORKERS) as pool:
        for done, (row, result) in enumerate(pool.map(resolve, failed), 1):
            if isinstance(result, str) or not result:
                still_failed.append(row)
                reasons[result if isinstance(result, str) else "empty"] = (
                    reasons.get(result if isinstance(result, str) else "empty", 0) + 1
                )
            else:
                resolved.append((row, result))
            if done % 250 == 0:
                print(
                    f"{done}/{len(failed)} resolved, {len(still_failed)} failed",
                    flush=True,
                )
    print(f"cargo resolved {len(resolved)} of {len(failed)}", flush=True)

    new_keys = sorted(
        {("cargo", name, version) for _, tree in resolved for _, name, version in tree}
        - set(known)
    )
    print(f"{len(new_keys)} package versions are new to the snapshot", flush=True)
    with ThreadPoolExecutor(WORKERS * 2) as pool:
        links = dict(
            zip(new_keys, pool.map(lambda k: repository(fetch_json, *k), new_keys))
        )
    unknown_repo = sum(link is None for link in links.values())
    repo_of = {key: node.repo for key, node in known.items()}
    repo_of.update({key: link or "" for key, link in links.items()})

    new_repos = sorted({link for link in links.values() if link} - set(repos))
    print(f"{len(new_repos)} new repositories to look up", flush=True)
    with ThreadPoolExecutor(WORKERS * 2) as pool:
        for result in pool.map(lambda r: scorecard(fetch_json, r), new_repos):
            repos[result.repo] = result

    advisories = {key: node.osv_advisories for key, node in known.items()}
    for start in range(0, len(new_keys), 500):
        batch = new_keys[start : start + 500]
        _, counts = batch_counts(fetch_json, batch)
        advisories.update(
            zip(batch, counts)
            if len(counts) == len(batch)
            else [(k, None) for k in batch]
        )

    for row, tree in resolved:
        for relation, name, version in tree:
            key = ("cargo", name, version)
            nodes.append(
                NodeRow(
                    row.name,
                    "cargo",
                    relation,
                    name,
                    version,
                    repo_of.get(key, ""),
                    advisories.get(key),
                )
            )
    write_rows(target / "nodes.csv", NodeRow, nodes)
    write_rows(target / "repos.csv", RepoRow, repos.values())
    write_rows(target / "failed_trees.csv", SampleRow, still_failed)
    with (target / "run.log").open("a") as log:
        log.write(
            f"cargo lock fallback 2026-12-17: {len(resolved)} of {len(failed)} failed trees resolved with "
            f"cargo {subprocess.run(['cargo', '--version'], capture_output=True, text=True, check=False).stdout.strip()}, "
            f"{len(still_failed)} still failed, {unknown_repo} repository lookups failed\n"
        )
    print(f"wrote {target}; reasons for failures: {reasons}", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
