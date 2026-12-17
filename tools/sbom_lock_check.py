"""Compare each Syft SBOM in a GUAC run folder with the lockfile it was made from.

Usage: python tools/sbom_lock_check.py data/2026-12-16-guac

Prints one line per root: packages in the lockfile, in the SBOM, and the
name@version pairs found on only one side. The wrapper project created for
each scan (bear-root) is not counted. PyPI names are compared after PEP 503
normalisation.
"""

import json
import sys
from pathlib import Path

from lockfiles import npm_packages, pypi_name, uv_packages

WRAPPER = "bear-root"


def from_lockfile(folder: Path, ecosystem: str) -> set[tuple[str, str]]:
    if ecosystem == "npm":
        text = (folder / "package-lock.json").read_text()
        return {
            (name, version)
            for name, version, _ in npm_packages(text)
            if version is not None
        }
    text = (folder / "uv.lock").read_text()
    return {
        (name, version)
        for name, version in uv_packages(text)
        if version is not None and name != WRAPPER
    }


def from_sbom(path: Path, ecosystem: str) -> set[tuple[str, str]]:
    found = set()
    for component in json.loads(path.read_text()).get("components", []):
        if not component.get("purl", "").startswith(f"pkg:{ecosystem}/"):
            continue
        name = component["name"]
        if component.get("group"):
            name = f"{component['group']}/{name}"
        if ecosystem == "pypi":
            name = pypi_name(name)
        if name != WRAPPER:
            found.add((name, component.get("version", "")))
    return found


def main(run: Path) -> None:
    total_lock = total_missing = total_extra = 0
    roots = 0
    for folder in sorted((run / "locks").iterdir()):
        if not (run / "sbom" / f"{folder.name}.cdx.json").exists():
            continue
        ecosystem = folder.name.split("-", 1)[0]
        lock = from_lockfile(folder, ecosystem)
        sbom = from_sbom(run / "sbom" / f"{folder.name}.cdx.json", ecosystem)
        missing, extra = sorted(lock - sbom), sorted(sbom - lock)
        print(
            f"{folder.name}\tlockfile {len(lock)}\tsbom {len(sbom)}\tmissing {missing}\textra {extra}"
        )
        total_lock += len(lock)
        total_missing += len(missing)
        total_extra += len(extra)
        roots += 1
    print(
        f"{roots} roots, {total_lock} lockfile packages, {total_missing} missing from the SBOMs, {total_extra} only in the SBOMs"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
