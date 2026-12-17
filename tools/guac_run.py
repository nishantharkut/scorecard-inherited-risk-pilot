"""Run the Syft and GUAC pipeline for every well scored npm and PyPI root of a snapshot.

Selects the roots that score 7 or more with 10 or more scored dependency repositories, takes
the sampled package with the largest tree for each, resolves it with npm or uv into a lockfile,
makes a CycloneDX 1.6 SBOM with Syft, loads the SBOMs into a local GUAC and exports the
scores, source links and vulnerabilities through GraphQL. Compare the result with
tools/guac_compare.py.

Network, needs npm, uv, syft, guacgql and guacone. Usage:
  python tools/guac_run.py data/2026-12-17-npm-pypi-top5000 data/2026-12-17-guac BIN_DIR [PORT]
"""

import json
import re
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.analysis.risk import keyed_root_scores
from bear_pilot.analysis.study import ROOT_GROUPS, Study

PORT = 8099  # override with the fifth argument when another server may be listening
MINIMUM = 10
TIMEOUT = 300
QUERIES = {
    "scorecards.json": "{ scorecards(scorecardSpec:{}) { source{type namespaces{namespace names{name}}} scorecard{aggregateScore timeScanned scorecardVersion checks{check score}} } }",
    "hassource.json": "{ HasSourceAt(hasSourceAtSpec:{}) { package{type namespaces{namespace names{name versions{version}}}} source{type namespaces{namespace names{name}}} } }",
    "vulns.json": "{ CertifyVuln(certifyVulnSpec:{}) { package{type namespaces{namespace names{name versions{version}}}} vulnerability{type vulnerabilityIDs{vulnerabilityID}} } }",
}


def slug(ecosystem: str, name: str) -> str:
    return f"{ecosystem}-{re.sub(r'[^A-Za-z0-9._-]', '_', name)}"


def select_roots(study: Study) -> list[tuple[str, str, str, str]]:
    """Return (ecosystem, name, version, repository) for each well scored root, largest tree first."""
    wanted = {
        root
        for root, group, _, _ in keyed_root_scores(study, MINIMUM)
        if group == ROOT_GROUPS[0] and root[0] in ("npm", "pypi")
    }
    best: dict[tuple[str, str], tuple[int, str, str]] = {}
    for (ecosystem, name), tree in study.trees.items():
        root = ecosystem, study.own[ecosystem, name] or "pkg:" + name
        if root not in wanted:
            continue
        version = next(n.version for n in tree if n.relation == "SELF")
        if root not in best or len(tree) > best[root][0]:
            best[root] = (len(tree), name, version)
    return sorted(
        (root[0], name, version, root[1]) for root, (_, name, version) in best.items()
    )


def run(command: list[str], folder: Path) -> tuple[bool, str]:
    result = subprocess.run(
        command,
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=TIMEOUT,
        check=False,
    )
    return result.returncode == 0, (result.stderr or result.stdout).strip()[-300:]


def resolve(args: tuple[str, str, str, Path, Path, Path]) -> tuple[str, str, str]:
    ecosystem, name, version, locks, sboms, syft = args
    folder = locks / slug(ecosystem, name)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        if ecosystem == "npm":
            (folder / "package.json").write_text(
                json.dumps(
                    {
                        "name": "bear-root",
                        "version": "0.0.0",
                        "private": True,
                        "dependencies": {name: version},
                    }
                )
            )
            ok, error = run(
                [
                    "npm",
                    "install",
                    "--package-lock-only",
                    "--ignore-scripts",
                    "--no-audit",
                    "--no-fund",
                    "--loglevel=error",
                ],
                folder,
            )
        else:
            (folder / "pyproject.toml").write_text(
                '[project]\nname = "bear-root"\nversion = "0.0.0"\nrequires-python = ">=3.12,<3.13"\n'
                f'dependencies = ["{name}=={version}"]\n'
                "[tool.uv]\nenvironments = [\"sys_platform == 'linux' and platform_machine == 'x86_64'\"]\n"
            )
            ok, error = run(
                ["uv", "lock", "--no-build", "--quiet", "--python", "3.12"], folder
            )
        if not ok:
            return slug(ecosystem, name), "lock failed", error
        ok, error = run(
            [
                str(syft),
                "-q",
                f"dir:{folder}",
                "-o",
                f"cyclonedx-json@1.6={sboms / (slug(ecosystem, name) + '.cdx.json')}",
                "--source-name",
                "bear-root",
                "--source-version",
                "0.0.0",
            ],
            folder,
        )
        return slug(ecosystem, name), "ok" if ok else "syft failed", "" if ok else error
    except subprocess.TimeoutExpired:
        return slug(ecosystem, name), "timeout", ""


def graphql(query: str, port: int) -> bytes:
    request = urllib.request.Request(
        f"http://localhost:{port}/query",
        data=json.dumps({"query": query}).encode(),
        headers={"content-type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return response.read()


def main(snapshot: Path, out: Path, bin_dir: Path, port: int = PORT) -> None:
    out, bin_dir = out.resolve(), bin_dir.resolve()
    study = Study.load(snapshot)
    roots = select_roots(study)
    locks, sboms = out / "locks", out / "sbom"
    for folder in (locks, sboms):
        folder.mkdir(parents=True, exist_ok=True)
    (out / "roots.tsv").write_text("".join("\t".join(r) + "\n" for r in roots))
    print(f"{len(roots)} roots", flush=True)

    outcomes = {}
    pending = [
        r for r in roots if not (sboms / (slug(r[0], r[1]) + ".cdx.json")).exists()
    ]
    with ThreadPoolExecutor(4) as pool:
        for done, (name, status, error) in enumerate(
            pool.map(
                resolve,
                [(e, n, v, locks, sboms, bin_dir / "syft") for e, n, v, _ in pending],
            ),
            1,
        ):
            outcomes[name] = status
            if status != "ok":
                print(f"{name}: {status} {error}", flush=True)
            if done % 20 == 0:
                print(f"{done}/{len(roots)} resolved", flush=True)
    scanned = [r for r in roots if (sboms / (slug(r[0], r[1]) + ".cdx.json")).exists()]
    (out / "roots.tsv").write_text("".join("\t".join(r) + "\n" for r in scanned))
    (out / "roots-failed.tsv").write_text(
        "".join("\t".join(r) + "\n" for r in roots if r not in scanned)
    )
    good = sum(status == "ok" for status in outcomes.values())
    print(
        f"{good} newly scanned, {len(list(sboms.glob('*.cdx.json')))} SBOMs in {sboms}",
        flush=True,
    )

    server = subprocess.Popen(
        [
            str(bin_dir / "guacgql"),
            "--gql-backend",
            "keyvalue",
            "--gql-listen-port",
            str(port),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(5)
        ingest = subprocess.run(
            [
                str(bin_dir / "guacone"),
                "collect",
                "files",
                str(sboms),
                "--add-depsdev-on-ingest",
                "--add-vuln-on-ingest",
                "--gql-addr",
                f"http://localhost:{port}/query",
            ],
            capture_output=True,
            text=True,
            timeout=3 * 3600,
            check=False,
        )
        tail = [
            line
            for line in (ingest.stderr + ingest.stdout).splitlines()
            if "completed ingest" in line
        ]
        print("guacone:", tail[-1][:200] if tail else "no completion line", flush=True)
        (out / "ingest.log").write_text(ingest.stderr + ingest.stdout)
        for name, query in QUERIES.items():
            (out / name).write_bytes(graphql(query, port))
    finally:
        server.terminate()
    print(f"wrote {out}", flush=True)


if __name__ == "__main__":
    main(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        Path(sys.argv[3]),
        int(sys.argv[4]) if len(sys.argv) > 4 else PORT,
    )
