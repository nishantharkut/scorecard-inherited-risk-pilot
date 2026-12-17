from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .http import Fetch, fetch_json
from .io import SampleRow, write_rows

REGISTRIES = {
    "npm": "npmjs.org",
    "pypi": "pypi.org",
    "cargo": "crates.io",
    "maven": "repo1.maven.org",
    "go": "proxy.golang.org",
}
HAS_DOWNLOADS = frozenset(("npm", "pypi", "cargo"))
PAGE_SIZE = 100
SAMPLE_WORKERS = 8


def ranking_page(
    fetch: Fetch, registry: str, sort: str, page: int
) -> list[dict[str, str]]:
    """Fetch one page of a ranking from ecosyste.ms."""
    url = (
        f"https://packages.ecosyste.ms/api/v1/registries/{registry}/packages"
        f"?sort={sort}&order=desc&per_page={PAGE_SIZE}&page={page}"
    )
    # Deep pages can take over a minute when ecosyste.ms has not cached them.
    status, batch = fetch(url, timeout=180)
    if status != 200:
        raise SystemExit(f"ecosyste.ms returned HTTP {status} for {registry}")
    return batch


def sample(
    path: Path,
    size: int,
    ecosystems: Sequence[str],
    fetch: Fetch = fetch_json,
    workers: int = SAMPLE_WORKERS,
) -> None:
    """Write a CSV of the top packages by downloads and by dependent repositories."""
    pages = -(-size // PAGE_SIZE)
    jobs = []
    for ecosystem in ecosystems:
        rankings = [("rank_dependents", "dependent_repos_count")]
        if ecosystem in HAS_DOWNLOADS:
            rankings.insert(0, ("rank_downloads", "downloads"))
        for field, sort in rankings:
            jobs.extend((ecosystem, field, sort, page) for page in range(1, pages + 1))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        batches = list(
            pool.map(
                lambda job: ranking_page(fetch, REGISTRIES[job[0]], job[2], job[3]),
                jobs,
            )
        )

    # An empty page means the ranking has ended, so later pages add nothing.
    ranked: dict[tuple[str, str], list[dict[str, str]]] = {}
    ended: set[tuple[str, str]] = set()
    for (ecosystem, field, _, _), batch in zip(jobs, batches):
        key = ecosystem, field
        if key not in ended:
            ranked.setdefault(key, []).extend(batch)
            if not batch:
                ended.add(key)

    rows: dict[tuple[str, str], SampleRow] = {}
    for (ecosystem, field), packages in ranked.items():
        for rank, package in enumerate(packages[:size], 1):
            version = package.get("latest_release_number")
            if version:
                name = package["name"]
                row = rows.setdefault(
                    (ecosystem, name), SampleRow(ecosystem, name, version)
                )
                setattr(row, field, rank)
    write_rows(path, SampleRow, rows.values())
    for ecosystem in ecosystems:
        group = [row for row in rows.values() if row.ecosystem == ecosystem]
        both = sum(
            row.rank_downloads is not None and row.rank_dependents is not None
            for row in group
        )
        print(f"{ecosystem}: {len(group)} packages, {both} in both top-{size} lists")
