import json
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import StringIO
from pathlib import Path
from typing import Any

from .depsdev import TreeUnavailable, dependency_tree, repository
from .http import Fetch, fetch_json
from .io import NodeRow, RepoRow, SampleRow, atomic_text, parse_rows, write_rows
from .osv import batch_counts
from .scorecard import scorecard

COLLECT_WORKERS = 12


def _read_checkpoint(path: Path) -> Iterator[Any]:
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def _write_checkpoint(path: Path, records: Iterable[object]) -> None:
    with atomic_text(path) as stream:
        for record in records:
            stream.write(json.dumps(record, separators=(",", ":")) + "\n")


def collect(
    sample_path: Path,
    folder: Path,
    fetch: Fetch = fetch_json,
    workers: int = COLLECT_WORKERS,
    *,
    resume: bool = False,
) -> None:
    """Collect dependency trees, Scorecard results and OSV counts for a sample."""
    sample_bytes = sample_path.read_bytes()
    sample_hash = sha256(sample_bytes).hexdigest()
    sample = parse_rows(StringIO(sample_bytes.decode("utf-8"), newline=""), SampleRow)
    folder.mkdir(parents=True, exist_ok=True)
    checkpoint = folder / ".checkpoint"
    checkpoint.mkdir(exist_ok=True)
    trees_path = checkpoint / f"{sample_hash}.trees.jsonl"
    links_path = checkpoint / f"{sample_hash}.links.jsonl"
    scores_path = checkpoint / f"{sample_hash}.scores.jsonl"
    if not resume:
        for path in (scores_path, links_path, trees_path):
            path.unlink(missing_ok=True)

    nodes: list[NodeRow] = []
    failed: list[SampleRow] = []

    def tree(row: SampleRow) -> list[NodeRow]:
        try:
            dependencies = dependency_tree(fetch, row.ecosystem, row.name, row.version)
        except TreeUnavailable:
            return []
        return [
            NodeRow(
                row.name,
                row.ecosystem,
                dependency.relation,
                dependency.name,
                dependency.version,
            )
            for dependency in dependencies
        ]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        if trees_path.exists():
            trees = (
                [NodeRow(**node) for node in resolved]
                for resolved in _read_checkpoint(trees_path)
            )
        else:
            trees = list(pool.map(tree, sample))
            _write_checkpoint(
                trees_path, ([vars(node) for node in resolved] for resolved in trees)
            )
        for row, resolved in zip(sample, trees, strict=True):
            if resolved:
                nodes.extend(resolved)
            else:
                failed.append(row)
        print(
            f"trees: {len(sample) - len(failed)} resolved, {len(failed)} failed",
            flush=True,
        )

        distinct = sorted({node.package_key for node in nodes})
        repo_map = {}
        if links_path.exists():
            repo_map = {tuple(key): repo for key, repo in _read_checkpoint(links_path)}
        pending = [key for key in distinct if repo_map.get(key) is None]
        repo_map.update(
            zip(pending, pool.map(lambda key: repository(fetch, *key), pending))
        )
        _write_checkpoint(links_path, ((key, repo_map[key]) for key in distinct))
        lookup_failures = sum(repo_map[key] is None for key in distinct)
        linked = sum(bool(repo) for repo in repo_map.values())
        print(
            f"{len(distinct)} distinct package versions, {linked} with a GitHub repo",
            flush=True,
        )

        repos = sorted({repo for repo in repo_map.values() if repo})
        scores = {}
        if scores_path.exists():
            scores = {
                record["repo"]: RepoRow(**record)
                for record in _read_checkpoint(scores_path)
                if record["status"] != "error"
            }
        pending_repos = [repo for repo in repos if repo not in scores]
        scores.update(
            (result.repo, result)
            for result in pool.map(lambda repo: scorecard(fetch, repo), pending_repos)
        )
        results = [scores[repo] for repo in repos]
        _write_checkpoint(scores_path, (vars(result) for result in results))
        print(f"{len(repos)} distinct repositories looked up", flush=True)

    advisories: dict[tuple[str, str, str], int] = {}
    osv_failed = False
    for start in range(0, len(distinct), 500):
        batch = distinct[start : start + 500]
        status, counts = batch_counts(fetch, batch)
        if len(counts) != len(batch):
            print(
                f"WARNING: OSV batch failed with status {status}, so osv_advisories is blank for that batch",
                flush=True,
            )
            osv_failed = True
        else:
            advisories.update(zip(batch, counts))

    for node in nodes:
        node.repo = repo_map[node.package_key] or ""
        node.osv_advisories = advisories.get(node.package_key)
    if lookup_failures:
        print(
            f"{lookup_failures} package lookups failed, rerun with --resume", flush=True
        )

    partial = folder / "nodes.csv.partial"
    if osv_failed:
        write_rows(partial, NodeRow, nodes)
        raise SystemExit(f"OSV lookups failed. Wrote incomplete results to {partial}.")

    write_rows(folder / "repos.csv", RepoRow, results)
    write_rows(folder / "failed_trees.csv", SampleRow, failed)
    write_rows(folder / "nodes.csv", NodeRow, nodes)
    partial.unlink(missing_ok=True)
    print(f"wrote nodes.csv, repos.csv and failed_trees.csv to {folder}", flush=True)
