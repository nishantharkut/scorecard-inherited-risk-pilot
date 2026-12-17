"""Export the data behind the web explorer (web/) as JSON.

Usage: python tools/site_data.py web/public/data
"""

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bear_pilot.analysis import missing_data, relation_counts
from bear_pilot.analysis.risk import (
    advisory_association,
    advisory_roots,
    choice_sensitivity,
    common_gaps,
    indirect_only_shares,
    keyed_root_scores,
    low_shares,
    one_check_fix,
    own_score_relation,
    shared_weak_points,
)
from bear_pilot.analysis.study import LOW, ROOT_GROUPS, Study
from bear_pilot.stats import bootstrap_median

DATA = ROOT / "data"
MAIN = {
    "npm": "2026-12-17-npm-pypi-top5000",
    "pypi": "2026-12-17-npm-pypi-top5000",
    "cargo": "2026-12-17-cargo-top5000-lock",
}
SMALL = {"maven": "2026-12-14-cargo-maven-go", "go": "2026-12-14-cargo-maven-go"}
LABELS = {"npm": "npm", "pypi": "PyPI", "cargo": "Cargo", "maven": "Maven", "go": "Go"}
STRIP = ["npm", "pypi", "cargo"]
CHECKS = [
    "Binary-Artifacts",
    "Branch-Protection",
    "CI-Tests",
    "CII-Best-Practices",
    "Code-Review",
    "Contributors",
    "Dangerous-Workflow",
    "Dependency-Update-Tool",
    "Fuzzing",
    "License",
    "Maintained",
    "Packaging",
    "Pinned-Dependencies",
    "SAST",
    "Security-Policy",
    "Signed-Releases",
    "Token-Permissions",
    "Vulnerabilities",
]
Q1_CHECKS = [
    "CII-Best-Practices",
    "Fuzzing",
    "SAST",
    "Pinned-Dependencies",
    "Code-Review",
    "Token-Permissions",
    "Maintained",
    "Security-Policy",
    "Signed-Releases",
    "License",
    "Binary-Artifacts",
]
FP_CHECKS = [
    "CII-Best-Practices",
    "Branch-Protection",
    "SAST",
    "Fuzzing",
    "Pinned-Dependencies",
    "Token-Permissions",
    "Maintained",
    "Code-Review",
    "Security-Policy",
    "Signed-Releases",
    "Dependency-Update-Tool",
    "Binary-Artifacts",
    "License",
    "Dangerous-Workflow",
]
STATUS = [
    "scored",
    "scored_via_canonical_name",
    "scored_via_slash",
    "no_result",
    "no_repo",
]
STATUS_LABELS = [
    "at the plain API address",
    "under its canonical GitHub name",
    "only with a trailing slash",
    "no Scorecard result",
    "GitHub cannot find the repository",
    "no repository link",
    "lookup error",
]
MISSING_LABELS = {
    "scored": "scored at the plain address",
    "scored_via_canonical_name": "found under the canonical name",
    "scored_via_slash": "found only with a trailing slash",
    "no_result": "no Scorecard result",
    "no_repo": "GitHub cannot find the repository",
}
WELL_GROUP = ROOT_GROUPS[0]
MINIMUM = 10
EXAMPLES = {
    "npm": ["express", "react", "eslint", "axios"],
    "pypi": ["requests", "flask", "pandas", "jupyterlab"],
    "cargo": ["tokio", "serde", "clap", "reqwest"],
}


def checks_of(study: Study, repo: str) -> dict[str, int]:
    record = study.repos.get(repo)
    return record.checks_json if record else {}


def status_code(study: Study, repo: str) -> int:
    """Index into STATUS_LABELS."""
    if not repo:
        return 5
    record = study.repos.get(repo)
    status = record.status if record else "no_result"
    return STATUS.index(status) if status in STATUS else 6


def project_label(root: tuple[str, str]) -> str:
    repo = root[1]
    return (
        repo.removeprefix("github.com/")
        if repo.startswith("github.com/")
        else repo.removeprefix("pkg:")
    )


def root_shares(study: Study, ecosystem: str, project_index: dict) -> dict[str, dict]:
    """Per root score group: each root's weak share, from the same iterator and order as the reports."""
    groups: dict[str, dict[str, list]] = {g: defaultdict(list) for g in ROOT_GROUPS}
    for root, group, scores, _ in keyed_root_scores(study, MINIMUM):
        if root[0] != ecosystem:
            continue
        g = groups[group]
        g["values"].append(sum(s < LOW for s in scores) / len(scores))
        g["names"].append(project_label(root))
        g["projects"].append(project_index[root])
        g["scores"].append(study.score(root[1]))
        g["counts"].append(len(scores))
    out = {}
    for group, key in zip(ROOT_GROUPS, ("well", "rest"), strict=True):
        g = dict(groups[group])
        values = g.get("values", [])
        lo, hi = bootstrap_median(values) if values else (None, None)
        g["median"] = [statistics.median(values) if values else None, lo, hi]
        g["values"] = [round(v, 4) for v in values]
        if key == "rest":
            g = {"values": g["values"], "median": g["median"]}
        out[key] = g
    return out


def shared_weak(study: Study, top: int = 10) -> list:
    rows = []
    for repo, roots in shared_weak_points(study, repositories_only=True)[:top]:
        checks = checks_of(study, repo)
        rows.append(
            [
                repo,
                len(roots),
                study.score(repo),
                [checks.get(c) for c in FP_CHECKS],
            ]
        )
    return rows


def lookup_file(study: Study, ecosystem: str) -> tuple[dict, list[str], dict]:
    """Packages (one tree each) and projects (all packages of one repository merged)."""
    index: dict[str, int] = {}
    repos: list = []

    def ref(repo: str) -> int:
        if repo not in index:
            index[repo] = len(repos)
            checks = checks_of(study, repo)
            zeros = sum(
                1 << k
                for k, c in enumerate(CHECKS)
                if checks.get(c) == 0 and c != "Branch-Protection"
            )
            repos.append([repo, study.score(repo), status_code(study, repo), zeros])
        return index[repo]

    packages = []
    for (eco, name), tree in sorted(study.trees.items()):
        if eco != ecosystem:
            continue
        self_node = next((n for n in tree if n.relation == "SELF"), tree[0])
        own = study.own[eco, name]
        deps = sorted({n.repo for n in tree if study.is_inherited(n) and n.repo})
        packages.append(
            [name, self_node.version, ref(own) if own else -1, [ref(d) for d in deps]]
        )

    members: dict[tuple[str, str], list[str]] = defaultdict(list)
    for eco, name in sorted(study.trees):
        if eco == ecosystem:
            members[eco, study.own[eco, name] or "pkg:" + name].append(name)
    projects, project_index = [], {}
    for root, dependencies in sorted(study.root_dependencies.items()):
        if root[0] != ecosystem:
            continue
        project_index[root] = len(projects)
        deps = sorted({n.repo for n in dependencies if n.repo})
        own = root[1] if root[1].startswith("github.com/") else ""
        projects.append(
            [
                project_label(root),
                ref(own) if own else -1,
                [ref(d) for d in deps],
                members[root],
            ]
        )

    present = {p[0] for p in packages}
    picked = [n for n in EXAMPLES.get(ecosystem, []) if n in present]
    if len(picked) < 3:
        ranks = {
            r.name: r.rank_downloads or r.rank_dependents or 10**9
            for r in study.sample
            if r.ecosystem == ecosystem
        }
        ranked = sorted(
            (p for p in packages if len(p[3]) >= 8),
            key=lambda p: ranks.get(p[0], 10**9),
        )
        picked += [p[0] for p in ranked if p[0] not in picked][: 4 - len(picked)]
    return (
        {"repos": repos, "packages": packages, "projects": projects},
        picked,
        project_index,
    )


def missing(study: Study, key: str, label: str, folder: Path) -> dict:
    statuses, _, _ = missing_data(study)
    parts = [[MISSING_LABELS[s], statuses.get(s, 0)] for s in STATUS]
    other = sum(n for s, n in statuses.items() if s not in STATUS)
    if other:
        parts.append(["lookup error", other])
    return {
        "key": key,
        "label": label,
        "parts": parts,
        "trees": [len(study.trees), failed(folder)],
    }


def failed(folder: Path) -> int:
    path = folder / "failed_trees.csv"
    return max(0, len(path.read_text().splitlines()) - 1) if path.exists() else 0


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    studies = {
        name: Study.load(DATA / name)
        for name in sorted(set(MAIN.values()) | set(SMALL.values()))
    }
    eco_study = {e: studies[f] for e, f in {**MAIN, **SMALL}.items()}

    lookup, project_index = {}, {}
    for e in ["npm", "pypi", "cargo", "maven", "go"]:
        payload, examples, project_index[e] = lookup_file(eco_study[e], e)
        name = f"lookup-{e}.json"
        (out / name).write_text(json.dumps(payload, separators=(",", ":")))
        lookup[e] = {
            "label": LABELS[e] + (" (14 Dec)" if e in SMALL else ""),
            "file": name,
            "examples": examples,
        }

    strip = {
        e: {"label": LABELS[e], **root_shares(eco_study[e], e, project_index[e])}
        for e in STRIP
    }

    q1_cells: dict[str, dict[str, list[int]]] = defaultdict(dict)
    for e in STRIP:
        for check, cells in common_gaps(eco_study[e], [e]):
            if e in cells and cells[e][1]:
                q1_cells[check][e] = list(cells[e])
    q1 = [[c, q1_cells[c]] for c in Q1_CHECKS if c in q1_cells]

    np_study, cargo_study = studies[MAIN["npm"]], studies[MAIN["cargo"]]
    q3 = [
        {"label": "npm and PyPI", "rows": shared_weak(np_study)},
        {"label": "Cargo", "rows": shared_weak(cargo_study)},
    ]

    miss = [
        missing(np_study, "np", "npm and PyPI", DATA / MAIN["npm"]),
        missing(cargo_study, "cargo", "Cargo", DATA / MAIN["cargo"]),
    ]
    recovered = sum(p[1] for g in miss for p in g["parts"][1:3])
    looked = sum(p[1] for g in miss for p in g["parts"])
    distinct = len(set(np_study.repos) | set(cargo_study.repos))

    sensitivity = []
    for cut in (4, 5, 6):
        cells = {}
        for e in STRIP:
            cells[e] = {
                mode: (
                    statistics.median(values)
                    if (
                        values := low_shares(
                            eco_study[e], MINIMUM, low=cut, unscored=mode
                        ).get((e, WELL_GROUP))
                    )
                    else None
                )
                for mode in ("exclude", "above", "below")
            }
        sensitivity.append([cut, cells])

    depth = {}
    for e in STRIP:
        rel = relation_counts(eco_study[e], [e])
        only = indirect_only_shares(eco_study[e]).get(e, [])
        depth[e] = {
            "direct": list(rel.get((e, "DIRECT"), (0, 0))),
            "indirect": list(rel.get((e, "INDIRECT"), (0, 0))),
            "indirect_only_median": statistics.median(only) if only else None,
            "roots": len(only),
        }

    own_score = {}
    for e in STRIP:
        roots, rho, bands = own_score_relation(eco_study[e]).get(e, (0, None, {}))
        own_score[e] = {
            "roots": roots,
            "spearman": rho,
            "bands": [[b, n, m] for b, (n, m) in bands.items()],
        }

    fix = {}
    for e in STRIP:
        sim = one_check_fix(eco_study[e], e)
        fix[e] = {
            "weak": sim.weak,
            "reproduced": sim.reproduced,
            "lifted_any": sim.lifted_any,
            "lifted_any_unrounded": sim.lifted_any_unrounded,
            "branch_protection_did_not_run": sim.branch_protection_inconclusive,
            "by_check": [[c, n, sim.eligible[c]] for c, n in sim.lifted.items()],
        }

    vulnerable = {}
    for e in STRIP:
        study = eco_study[e]
        roots = advisory_roots(study)
        (n_low, k_low), (n_high, k_high), ratio, interval = advisory_association(
            study, e
        )
        vulnerable[e] = {
            "well_roots": list(roots.get((e, ROOT_GROUPS[0]), (0, 0))),
            "other_roots": list(roots.get((e, ROOT_GROUPS[1]), (0, 0))),
            "low": [n_low, k_low],
            "high": [n_high, k_high],
            "odds_ratio": ratio,
            "odds_interval": list(interval) if interval else None,
        }

    data = {
        "collected": "2026-12-17",
        "repo_url": "https://github.com/nishantharkut/scorecard-inherited-risk-pilot",
        "ecosystems": {e: LABELS[e] for e in STRIP},
        "cutoffs": {"low": LOW, "well": 7.0, "minimum_dependencies": MINIMUM},
        "hidden_risk": strip,
        "own_score": own_score,
        "depth": depth,
        "vulnerable": vulnerable,
        "checks_failing": q1,
        "shared_weak": {"checks": FP_CHECKS, "groups": q3},
        "one_check_fix": fix,
        "missing": {
            "groups": miss,
            "recovered": recovered,
            "lookups": looked,
            "distinct_repositories": distinct,
        },
        "sensitivity": sensitivity,
        "choices": {
            e: [
                [cut, minimum, n, value]
                for (cut, minimum), (n, value) in choice_sensitivity(
                    eco_study[e], e
                ).items()
            ]
            for e in STRIP
        },
        "lookup": {
            "order": list(lookup),
            "ecosystems": lookup,
            "checks": CHECKS,
            "status_labels": STATUS_LABELS,
        },
    }
    (out / "summary.json").write_text(json.dumps(data, indent=1))
    size = sum(p.stat().st_size for p in out.glob("*.json"))
    print(f"wrote {out} ({size / 1e6:.1f} MB)")
    for e in STRIP:
        m = strip[e]["well"]["median"]
        print(
            f"  {e}: {len(strip[e]['well']['values'])} roots scoring 7 or more, median {m[0]:.2f} [{m[1]:.2f}, {m[2]:.2f}]"
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
