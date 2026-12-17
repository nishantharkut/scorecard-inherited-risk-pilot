from .http import Fetch

ECOSYSTEMS = {
    "npm": "npm",
    "pypi": "PyPI",
    "go": "Go",
    "maven": "Maven",
    "cargo": "crates.io",
    "nuget": "NuGet",
}
BASE = "https://api.osv.dev/v1"


def query(ecosystem: str, name: str, version: str) -> dict[str, str | dict[str, str]]:
    return {
        "package": {"name": name, "ecosystem": ECOSYSTEMS[ecosystem]},
        "version": version.lstrip("v") if ecosystem == "go" else version,
    }


def advisory_count(fetch: Fetch, ecosystem: str, name: str, version: str) -> int | None:
    code, data = fetch(f"{BASE}/query", query(ecosystem, name, version))
    return len((data or {}).get("vulns", [])) if code == 200 else None


def batch_counts(
    fetch: Fetch, packages: list[tuple[str, str, str]]
) -> tuple[int, list[int]]:
    code, data = fetch(
        f"{BASE}/querybatch", {"queries": [query(*package) for package in packages]}
    )
    results = data.get("results") if code == 200 and isinstance(data, dict) else None
    if not isinstance(results, list) or len(results) != len(packages):
        return code, []
    counts = []
    for result in results:
        vulns = result.get("vulns", []) if isinstance(result, dict) else None
        if not isinstance(vulns, list):
            return code, []
        counts.append(len(vulns))
    return code, counts
