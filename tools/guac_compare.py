"""Compare weak dependency shares from GUAC with a Scorecard API snapshot.

The roots score 7 or more. GUAC 1.1.0 was loaded from Syft SBOMs.
The saved GUAC source links are package-level. The deps.dev comparison uses exact releases.
Offline. Usage: python tools/guac_compare.py GUAC_FOLDER NPM_PYPI_SNAPSHOT_FOLDER
"""

import csv
import json
import sys
from pathlib import Path
from statistics import median
from typing import NamedTuple
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.analysis.package_repos import package_name, release_repositories
from bear_pilot.io import NodeRow, read_rows


class Row(NamedTuple):
    ecosystem: str
    name: str
    version: str
    packages: int
    packages_with_source_in_guac: int
    repos_scored_in_guac: int
    guac_share: float | None
    same_repos_guac_share: float | None
    same_repos_api_share: float | None
    repos_scored_direct: int
    direct_share: float | None
    root_guac: float | None
    root_api: float | None


H = Path(sys.argv[1])
B = Path(sys.argv[2])  # GUAC export folder, npm-pypi snapshot folder
J = lambda f: json.loads((H / f).read_text())["data"]


def src(s):
    n = s["namespaces"][0]
    return (n["namespace"] + "/" + n["names"][0]["name"]).lower().removesuffix(".git")


def pk(p):
    n = p["namespaces"][0]
    name = (n["namespace"] + "/" if n["namespace"] else "") + n["names"][0]["name"]
    return p["type"], package_name(p["type"], name)


guac = {}
for x in J("scorecards.json")["scorecards"]:
    r = src(x["source"])
    c = x["scorecard"]
    if r not in guac or c["timeScanned"] > guac[r][2]:
        guac[r] = (
            round(c["aggregateScore"], 1),
            c["timeScanned"][:10],
            c["timeScanned"],
        )
link = {}
for x in J("hassource.json")["HasSourceAt"]:
    package = x["package"]
    versions = package["namespaces"][0]["names"][0]["versions"]
    key = pk(package)
    for version in [v["version"] for v in versions] or [None]:
        link.setdefault((*key, version), set()).add(src(x["source"]))


def sources(key, version):
    return link.get((*key, version)) or link.get((*key, None), ())


api = {}
for r in csv.DictReader((B / "repos.csv").read_text().splitlines()):
    if r["score"]:
        api[r["repo"].lower()] = (float(r["score"]), r["scorecard_date"][:10])
dd = release_repositories(read_rows(B / "nodes.csv", NodeRow))
vul = {}
for x in J("vulns.json")["CertifyVuln"]:
    p = x["package"]
    v = p["namespaces"][0]["names"][0]["versions"][0]["version"]
    for i in x["vulnerability"]["vulnerabilityIDs"]:
        if x["vulnerability"]["type"] != "novuln":
            vul.setdefault((pk(p), v), set()).add(i["vulnerabilityID"])


def purl(p):
    t, rest = p.removeprefix("pkg:").split("/", 1)
    rest = rest.split("?")[0]
    n, v = rest.rsplit("@", 1)
    return (t, package_name(t, unquote(n))), unquote(v)


rows = []
pkgs = set()
vp = set()
for l in (H / "roots.tsv").read_text().splitlines():
    e, n, v, own = l.split("\t")
    f = H / "sbom" / (e + "-" + n.replace("/", "_").replace("@", "_") + ".cdx.json")
    ps = {
        purl(c["purl"])
        for c in json.loads(f.read_text())["components"]
        if c["type"] == "library" and c.get("purl")
    }
    ps = {p for p in ps if p[0][1] not in ("bear-root", package_name(e, n))}
    pkgs |= ps
    vp |= {p for p in ps if (p[0], p[1]) in vul}
    gr = {r for p in ps for r in sources(*p)} - {own}
    dr = {
        dd[(*key, version)].lower() for key, version in ps if (*key, version) in dd
    } - {own}
    g = [guac[r][0] for r in gr if r in guac]
    d = [api[r][0] for r in dr if r in api]
    both = [r for r in gr if r in guac and r in api]
    sh = lambda s: sum(x < 5 for x in s) / len(s) if s else None
    rows.append(
        Row(
            e,
            n,
            v,
            len(ps),
            sum(bool(sources(*p)) for p in ps),
            len(g),
            sh(g),
            sh([guac[r][0] for r in both]),
            sh([api[r][0] for r in both]),
            len(d),
            sh(d),
            guac.get(own, (None,))[0],
            api.get(own, (None,))[0],
        )
    )
print(*Row._fields, sep="\t")
for r in rows:
    print(*[f"{x:.2f}" if isinstance(x, float) else x for x in r], sep="\t")


def median_share(group, field):
    return 100 * median(
        getattr(r, field) for r in group if getattr(r, field) is not None
    )


for e in ("npm", "pypi"):
    R = [r for r in rows if r.ecosystem == e]
    print(
        e,
        len(R),
        f"projects. median weak share: GUAC {median_share(R, 'guac_share'):.0f}%  "
        f"same repos GUAC {median_share(R, 'same_repos_guac_share'):.0f}% "
        f"API {median_share(R, 'same_repos_api_share'):.0f}%  "
        f"direct {median_share(R, 'direct_share'):.0f}%",
        "| root score 7 or more in GUAC:",
        sum((r.root_guac or 0) >= 7 for r in R),
        "| half+ weak GUAC",
        sum(r.guac_share >= 0.5 for r in R),
        "direct",
        sum(r.direct_share is not None and r.direct_share >= 0.5 for r in R),
        "| packages without source in GUAC",
        sum(r.packages - r.packages_with_source_in_guac for r in R),
        "of",
        sum(r.packages for r in R),
    )
used = {r for p in pkgs for r in sources(*p)}
b = [r for r in used if r in guac and r in api]
print(
    "unique package versions",
    len(pkgs),
    "| repos",
    len(used),
    "scored in GUAC",
    sum(r in guac for r in used),
    "both",
    len(b),
    "cross 5:",
    sum((guac[r][0] < 5) != (api[r][0] < 5) for r in b),
    "differ:",
    sum(abs(guac[r][0] - api[r][0]) > 0.05 for r in b),
)
print(
    "GUAC scan dates",
    sorted({guac[r][1] for r in used if r in guac})[:3],
    "..",
    sorted({guac[r][1] for r in used if r in guac})[-2:],
    "median",
    sorted(guac[r][1] for r in b)[len(b) // 2],
    "| API median",
    sorted(api[r][1] for r in b)[len(b) // 2],
)
print(
    "package versions with an advisory in GUAC/OSV:",
    len(vp),
    sorted((p[0][1], p[1]) for p in vp)[:12],
)
miss = [(key, version) for key, version in pkgs if not sources(key, version)]
print(
    "no source in GUAC",
    len(miss),
    "of which deps.dev snapshot has an exact release repo",
    sum((*key, version) in dd for key, version in miss),
    sorted({key[1] for key, _ in miss}),
)
