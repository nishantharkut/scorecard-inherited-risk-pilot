"""Match dependency releases to the repositories observed in a snapshot."""

import re
from collections import defaultdict
from collections.abc import Iterable

from ..io import NodeRow

PackageRelease = tuple[str, str, str]


def package_name(ecosystem: str, name: str) -> str:
    if ecosystem == "pypi":
        return re.sub(r"[-_.]+", "-", name).lower()
    return name.lower()


def release_repositories(nodes: Iterable[NodeRow]) -> dict[PackageRelease, str]:
    """Keep only release keys with a single observed repository."""
    candidates: dict[PackageRelease, set[str]] = defaultdict(set)
    for node in nodes:
        if node.version and node.repo:
            key = (
                node.ecosystem,
                package_name(node.ecosystem, node.name),
                node.version,
            )
            candidates[key].add(node.repo)
    return {
        key: next(iter(repos)) for key, repos in candidates.items() if len(repos) == 1
    }
