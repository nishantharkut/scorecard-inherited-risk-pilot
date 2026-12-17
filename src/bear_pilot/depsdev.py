from dataclasses import dataclass
from urllib.parse import quote

from .http import Fetch


@dataclass(frozen=True)
class Dependency:
    name: str
    version: str
    relation: str


class TreeUnavailable(Exception):
    pass


def package_url(ecosystem: str, name: str) -> str:
    return (
        f"https://api.deps.dev/v3/systems/{ecosystem}/packages/{quote(name, safe='')}"
    )


def version_url(ecosystem: str, name: str, version: str) -> str:
    return f"{package_url(ecosystem, name)}/versions/{version}"


def dependency_tree(
    fetch: Fetch, ecosystem: str, name: str, version: str
) -> list[Dependency]:
    url = version_url(ecosystem, name, version)
    endpoint = "requirements" if ecosystem == "go" else "dependencies"
    status, data = fetch(f"{url}:{endpoint}")
    if status != 200 or data is None:
        raise TreeUnavailable(f"deps.dev returned HTTP {status} for {name}@{version}")
    if ecosystem == "go":
        requirements = data.get("go", {})
        return [Dependency(name, version, "SELF")] + [
            Dependency(item["name"], item["requirement"], relation)
            for relation, key in (
                ("DIRECT", "directDependencies"),
                ("INDIRECT", "indirectDependencies"),
            )
            for item in requirements.get(key, [])
        ]
    if not data.get("nodes"):
        raise TreeUnavailable(
            f"deps.dev could not resolve a tree for {name}@{version}: {data.get('error', 'no nodes returned')}"
        )
    return [
        Dependency(
            node["versionKey"]["name"],
            node["versionKey"]["version"],
            node.get("relation", ""),
        )
        for node in data["nodes"]
    ]


def repository(fetch: Fetch, ecosystem: str, name: str, version: str) -> str | None:
    """Return the GitHub repository, an empty string for no link, or None on failure."""
    # Some PyPI packages also list a GitHub Sponsors page, which is not a repository.
    status, data = fetch(version_url(ecosystem, name, version))
    if status != 200 or not isinstance(data, dict):
        return None
    candidates = [
        project
        for project in data.get("relatedProjects", [])
        if project.get("projectKey", {}).get("id", "").startswith("github.com/")
        and not project["projectKey"]["id"].startswith("github.com/sponsors/")
    ]
    candidates.sort(key=lambda project: project.get("relationType") != "SOURCE_REPO")
    return candidates[0]["projectKey"]["id"] if candidates else ""
