"""Read package names and versions from npm package-lock.json and uv.lock text."""

import json
import re
import tomllib
from collections.abc import Iterator


def pypi_name(name: str) -> str:
    """Normalise a PyPI project name as PEP 503 describes."""
    return re.sub(r"[-_.]+", "-", name).lower()


def npm_packages(text: str) -> Iterator[tuple[str, str | None, bool]]:
    """Yield name, version and dev flag for each installed package in package-lock.json."""
    for path, entry in json.loads(text).get("packages", {}).items():
        if path:
            name = entry.get("name") or path.rsplit("node_modules/", 1)[-1]
            yield name, entry.get("version"), bool(entry.get("dev"))


def uv_packages(text: str) -> Iterator[tuple[str, str | None]]:
    """Yield normalised name and version for each package in uv.lock."""
    for entry in tomllib.loads(text).get("package", []):
        yield pypi_name(entry["name"]), entry.get("version")
