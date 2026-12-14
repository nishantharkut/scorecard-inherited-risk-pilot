#!/usr/bin/env python3
"""Check the dependencies of one package version against OpenSSF Scorecard and OSV.

Usage:
    python3 bear_probe.py <npm|pypi|go|maven|cargo|nuget> <package> <version> [output_dir]

For every package in the resolved dependency tree (deps.dev) it records:
  - the GitHub repository deps.dev links to the package, if any
  - the Scorecard API answer: a score, "no_result" (HTTP 404) or "error" (anything else, after retries)
    A 404 is retried with a trailing slash, and then with the repository's exact name from the GitHub API,
    because deps.dev lowercases repository names and the Scorecard API is case sensitive.
    Set GITHUB_TOKEN (or GH_TOKEN) to avoid GitHub's low anonymous rate limit.
  - the number of OSV advisories for that exact version

It prints a summary for dependencies only (the package itself is reported separately)
and writes <output_dir>/<package>-<version>.csv. Standard library only.
"""
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

OSV_ECOSYSTEM = {"npm": "npm", "pypi": "PyPI", "go": "Go", "maven": "Maven", "cargo": "crates.io", "nuget": "NuGet"}
HEADERS = {"Content-Type": "application/json", "User-Agent": "scorecard-inherited-risk-pilot"}


def call(url, body=None, retries=3):
    """Return (status, parsed_json_or_None). status is the HTTP code, or 0 after repeated network errors."""
    data = json.dumps(body).encode() if body is not None else None
    status = 0
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, json.load(resp)
        except urllib.error.HTTPError as err:
            status = err.code
            if err.code == 404:
                return 404, None
        except Exception:
            status = 0
        time.sleep(1 + attempt)
    return status, None


def github_full_name(owner_repo):
    """Return (full_name, status). status is "ok", "not_a_repo" (HTTP 404) or "error"."""
    headers = {"User-Agent": "scorecard-inherited-risk-pilot", "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    for attempt in range(3):
        req = urllib.request.Request(f"https://api.github.com/repos/{owner_repo}", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)["full_name"], "ok"
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None, "not_a_repo"
        except Exception:
            pass
        time.sleep(1 + attempt)
    return None, "error"


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    eco, name, version = sys.argv[1], sys.argv[2], sys.argv[3]
    outdir = sys.argv[4] if len(sys.argv) > 4 else "."
    if eco not in OSV_ECOSYSTEM:
        sys.exit("ecosystem must be one of: " + ", ".join(OSV_ECOSYSTEM))

    quoted = urllib.parse.quote(name, safe="")
    if eco == "go":
        # deps.dev has no resolved dependency graph for Go modules (HTTP 404 on :dependencies),
        # so use the go.mod requirements it serves. These are the declared minimum versions,
        # not a full resolution.
        status, req = call(f"https://api.deps.dev/v3/systems/go/packages/{quoted}/versions/{version}:requirements")
        if req is None:
            sys.exit(f"deps.dev returned HTTP {status} for {name}@{version}")
        go = req.get("go", {})
        nodes = [{"versionKey": {"name": name, "version": version}, "relation": "SELF"}]
        nodes += [{"versionKey": {"name": d["name"], "version": d["requirement"]}, "relation": "DIRECT"}
                  for d in go.get("directDependencies", [])]
        nodes += [{"versionKey": {"name": d["name"], "version": d["requirement"]}, "relation": "INDIRECT"}
                  for d in go.get("indirectDependencies", [])]
    else:
        status, tree = call(f"https://api.deps.dev/v3/systems/{eco}/packages/{quoted}/versions/{version}:dependencies")
        if tree is None:
            sys.exit(f"deps.dev returned HTTP {status} for {name}@{version}")
        if not tree.get("nodes"):
            sys.exit(f"deps.dev could not resolve a tree for {name}@{version}: {tree.get('error', 'no nodes returned')}")
        nodes = tree["nodes"]
    print(f"{name}@{version}: {len(nodes)} nodes in the resolved tree", flush=True)

    rows = []
    for i, node in enumerate(nodes, 1):
        key = node["versionKey"]
        pkg, ver = key["name"], key["version"]
        _, info = call(f"https://api.deps.dev/v3/systems/{eco}/packages/{urllib.parse.quote(pkg, safe='')}/versions/{ver}")
        repos = [p["projectKey"]["id"] for p in (info or {}).get("relatedProjects", [])
                 if p.get("projectKey", {}).get("id", "").startswith("github.com/")]
        repo = repos[0] if repos else ""
        score, sc_status = "", "no_repo"
        if repo:
            code, sc = call(f"https://api.securityscorecards.dev/projects/{repo}")
            slash = False
            if code == 404:
                # The Scorecard CDN can serve a stale 404 for a repository that has a result.
                # The same URL with a trailing slash can return 200 (ossf/scorecard-webapp#1087).
                code, sc = call(f"https://api.securityscorecards.dev/projects/{repo}/")
                slash = code == 200
            if code == 404:
                # deps.dev lowercases repository names. The Scorecard API is case sensitive and does not
                # follow GitHub renames, so ask GitHub for the exact current name and try that.
                path = repo.split("github.com/", 1)[1]
                full, gh_status = github_full_name(path)
                if gh_status == "ok" and full != path:
                    code, sc = call(f"https://api.securityscorecards.dev/projects/github.com/{full}")
                    if code == 404:
                        code, sc = call(f"https://api.securityscorecards.dev/projects/github.com/{full}/")
                    if code == 200 and sc and sc.get("score") is not None:
                        score, sc_status = sc["score"], "scored_via_canonical_name"
                    elif code == 404:
                        sc_status = "no_result"
                    else:
                        sc_status = "error"
                elif gh_status == "ok":
                    sc_status = "no_result"
                elif gh_status == "not_a_repo":
                    sc_status = "no_repo"
                else:
                    sc_status = "error"
            elif code == 200 and sc and sc.get("score") is not None:
                score, sc_status = sc["score"], ("scored_via_slash" if slash else "scored")
            else:
                sc_status = "error"
        code, osv = call("https://api.osv.dev/v1/query", {"package": {"name": pkg, "ecosystem": OSV_ECOSYSTEM[eco]}, "version": ver.lstrip("v") if eco == "go" else ver})
        osv_count = len((osv or {}).get("vulns", [])) if code == 200 else ""
        rows.append({"package": pkg, "version": ver, "relation": node.get("relation", ""), "repo": repo,
                     "scorecard_status": sc_status, "score": score, "osv_advisories": osv_count})
        print(f"  {i}/{len(nodes)} {pkg}@{ver} {sc_status} {score}", flush=True)

    path = f"{outdir.rstrip('/')}/{name.replace('/', '_').replace(':', '_')}-{version}.csv"
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    deps = [r for r in rows if r["relation"] != "SELF"]
    root = [r for r in rows if r["relation"] == "SELF"]
    print(f"\nwrote {path}")
    if root:
        print(f"package itself: score={root[0]['score'] or 'none'} status={root[0]['scorecard_status']} osv_advisories={root[0]['osv_advisories']}")
    for label, group in (("all dependencies", deps),
                         ("direct", [r for r in deps if r["relation"] == "DIRECT"]),
                         ("indirect", [r for r in deps if r["relation"] == "INDIRECT"])):
        scored = [r for r in group if r["scorecard_status"].startswith("scored")]
        count = lambda s: sum(1 for r in group if r["scorecard_status"] == s)
        low = sum(1 for r in scored if float(r["score"]) < 5)
        adv = sum(1 for r in group if r["osv_advisories"] not in ("", 0))
        print(f"{label}: {len(group)} | scored {len(scored)} (trailing slash {count('scored_via_slash')}, exact GitHub name {count('scored_via_canonical_name')}) | no_result {count('no_result')} | no_repo {count('no_repo')} | "
              f"error {count('error')} | score<5 {low} | with OSV advisories {adv}")
    errors = sum(1 for r in rows if r["scorecard_status"] == "error" or r["osv_advisories"] == "")
    if errors:
        print(f"WARNING: {errors} lookups failed after retries. Rerun before quoting these counts.")


if __name__ == "__main__":
    main()
