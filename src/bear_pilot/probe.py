from collections import Counter, defaultdict
from pathlib import Path

from .depsdev import TreeUnavailable, dependency_tree, repository
from .http import Fetch, fetch_json
from .io import ProbeRow, RepoRow, read_rows, write_rows
from .osv import advisory_count
from .scorecard import scorecard


def dependency_counts(rows: list[ProbeRow]) -> Counter[str]:
    """Count Scorecard statuses, low scores and OSV advisories in probe rows."""
    counts = Counter(row.scorecard_status for row in rows)
    counts["deps"] = len(rows)
    counts["scored_total"] = sum(
        row.scorecard_status.startswith("scored") for row in rows
    )
    counts["low"] = sum(
        row.scorecard_status.startswith("scored")
        and row.score is not None
        and row.score < 5
        for row in rows
    )
    counts["adv"] = sum(bool(row.osv_advisories) for row in rows)
    return counts


def probe(
    ecosystem: str, name: str, version: str, folder: Path, fetch: Fetch = fetch_json
) -> None:
    try:
        nodes = dependency_tree(fetch, ecosystem, name, version)
    except TreeUnavailable as error:
        raise SystemExit(str(error)) from error
    print(f"{name}@{version}: {len(nodes)} nodes in the resolved tree", flush=True)

    rows = []
    for index, node in enumerate(nodes, 1):
        repo = repository(fetch, ecosystem, node.name, node.version)
        result = (
            RepoRow("", "error", None, "", "", {})
            if repo is None
            else scorecard(fetch, repo)
        )
        advisories = advisory_count(fetch, ecosystem, node.name, node.version)
        rows.append(
            ProbeRow(
                node.name,
                node.version,
                node.relation,
                repo or "",
                result.status,
                result.score,
                result.scorecard_date,
                result.scorecard_version,
                advisories,
            )
        )
        display = "" if result.score is None else result.score
        print(
            f"  {index}/{len(nodes)} {node.name}@{node.version} {result.status} {display}",
            flush=True,
        )

    path = folder / f"{name.replace('/', '_').replace(':', '_')}-{version}.csv"
    write_rows(path, ProbeRow, rows)
    print(f"\nwrote {path}")
    root = next((row for row in rows if row.relation == "SELF"), None)
    if root:
        advisories = "" if root.osv_advisories is None else root.osv_advisories
        print(
            f"package itself: score={root.score or 'none'} status={root.scorecard_status} osv_advisories={advisories}"
        )
    deps = [row for row in rows if row.relation != "SELF"]
    for label, group in (
        ("all dependencies", deps),
        ("direct", [row for row in deps if row.relation == "DIRECT"]),
        ("indirect", [row for row in deps if row.relation == "INDIRECT"]),
    ):
        count = dependency_counts(group)
        print(
            f"{label}: {count['deps']} dependencies, {count['scored_total']} scored "
            f"(found with a trailing slash {count['scored_via_slash']}, "
            f"with the exact GitHub name {count['scored_via_canonical_name']}), "
            f"{count['no_result']} with no Scorecard result, "
            f"{count['no_repo']} with no GitHub repo, {count['error']} lookup errors, "
            f"{count['low']} scored below 5, {count['adv']} with OSV advisories"
        )
    errors = sum(
        row.scorecard_status == "error" or row.osv_advisories is None for row in rows
    )
    if errors:
        print(
            f"WARNING: {errors} package rows have incomplete Scorecard or OSV results. "
            "Rerun before quoting these counts."
        )


def summarize(folder: Path) -> None:
    total: Counter[str] = Counter()
    print(
        f"{'package':<36}{'root':>5}{'deps':>6}{'scored':>8}{'noRes':>6}{'noRepo':>7}"
        f"{'<5':>5}{'slash':>6}{'name':>5}{'adv':>5}"
    )
    for path in sorted(folder.glob("*.csv")):
        rows = read_rows(path, ProbeRow)
        root = next((row.score for row in rows if row.relation == "SELF"), None)
        count = dependency_counts([row for row in rows if row.relation != "SELF"])
        score = "-" if root is None else f"{root:g}"
        print(
            f"{path.stem:<36}{score:>5}{count['deps']:>6}{count['scored_total']:>8}"
            f"{count['no_result']:>6}{count['no_repo']:>7}{count['low']:>5}"
            f"{count['scored_via_slash']:>6}{count['scored_via_canonical_name']:>5}{count['adv']:>5}"
        )
        total.update(count)
    print(
        f"\ndependencies: {total['deps']}, with a Scorecard score: {total['scored_total']}, "
        f"no result: {total['no_result']}, no GitHub repo linked: {total['no_repo']}"
    )
    share = 100 * total["low"] / max(1, total["scored_total"])
    print(f"scored below 5: {total['low']} of {total['scored_total']} ({share:.0f}%)")
    slash, canonical = total["scored_via_slash"], total["scored_via_canonical_name"]
    recovered = slash + canonical
    apparent = total["no_result"] + recovered
    print(
        f"results that looked missing but were not: {recovered} of {apparent} ({100 * recovered / max(1, apparent):.1f}%)"
    )
    print(
        f"  recovered with a trailing slash: {slash}, recovered with the exact GitHub name: {canonical}"
    )


def summarize_shared(folder: Path) -> None:
    trees: dict[str, set[Path]] = defaultdict(set)
    for path in sorted(folder.glob("*.csv")):
        for row in read_rows(path, ProbeRow):
            if (
                row.relation != "SELF"
                and row.repo
                and row.scorecard_status.startswith("scored")
                and row.score is not None
                and row.score < 5
            ):
                trees[row.repo.lower()].add(path)
    shared = [(repo, paths) for repo, paths in trees.items() if len(paths) > 1]
    print("distinct low-scoring repos:", len(trees))
    print("in 2 or more trees:", len(shared))
    print("in 3 or more trees:", sum(len(paths) > 2 for paths in trees.values()))
    for repo, paths in sorted(shared, key=lambda item: (-len(item[1]), item[0])):
        print(len(paths), repo)
