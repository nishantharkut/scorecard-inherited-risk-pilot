import random
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from statistics import median

from ..stats import bootstrap_median, spearman, wilson
from .study import LOW, ROOT_GROUPS, RootKey, Study

NO_SCORE_GROUP = "no repository or no score"
LOW_GROUP = f"dependency repository below {LOW}"
HIGH_GROUP = f"dependency repository {LOW} or more"
RankedRepos = list[tuple[str, set[RootKey]]]
UNSCORED_LABELS = {
    "exclude": "excluded",
    "above": "assumed at or above cutoff",
    "below": "assumed below cutoff",
}


def common_gaps(
    study: Study, ecosystems: list[str]
) -> list[tuple[str, dict[str, tuple[int, int]]]]:
    """Count low and applicable scored repositories for each check and ecosystem."""
    by_ecosystem: dict[str, set[str]] = {ecosystem: set() for ecosystem in ecosystems}
    for node in study.nodes:
        repo = study.repos.get(node.repo)
        if node.ecosystem in by_ecosystem and repo and repo.status.startswith("scored"):
            by_ecosystem[node.ecosystem].add(node.repo)

    checks = sorted(
        {
            check
            for repo in study.repos.values()
            if repo.status.startswith("scored")
            for check in repo.checks_json
        }
    )
    rows = []
    for check in checks:
        cells = {}
        for ecosystem, repos in by_ecosystem.items():
            values = [study.repos[repo].checks_json.get(check, -1) for repo in repos]
            applicable = [value for value in values if value >= 0]
            cells[ecosystem] = (
                sum(value < LOW for value in applicable),
                len(applicable),
            )
        rows.append((check, cells))
    return sorted(
        rows,
        key=lambda row: (
            -sum(low for low, _ in row[1].values())
            / max(1, sum(n for _, n in row[1].values()))
        ),
    )


def print_common_gaps(study: Study, ecosystems: list[str]) -> None:
    print("\nCOMMON GAPS BY CHECK: scored repositories below 5 on each check")
    print(
        "  Each cell shows low / applicable (percent). "
        "A check score of -1 means not applicable and is left out."
    )
    for check, cells in common_gaps(study, ecosystems):
        entries = (
            f"{eco} {low:3d}/{total:3d} ({100 * low / total:3.0f}%)"
            if total
            else f"{eco} n/a"
            for eco, (low, total) in cells.items()
        )
        print(f"  {check:24s}" + "   ".join(entries))


def root_dependency_scores(
    study: Study, minimum: int, only: set[RootKey] | None = None
) -> Iterator[tuple[str, str, list[float], int]]:
    """Yield ecosystem, root group, dependency scores and unscored count for each root."""
    for (ecosystem, _), group, scores, missing in keyed_root_scores(
        study, minimum, only
    ):
        yield ecosystem, group, scores, missing


def keyed_root_scores(
    study: Study,
    minimum: int,
    only: set[RootKey] | None = None,
    exclude: frozenset[str] = frozenset(),
) -> Iterator[tuple[RootKey, str, list[float], int]]:
    """Yield the root key, root group, dependency scores and unscored count for each root."""
    for (ecosystem, repo), dependencies in study.root_dependencies.items():
        if only is not None and (ecosystem, repo) not in only:
            continue
        group = study.root_group(repo)
        if group is None:
            continue
        repos = {
            node.repo for node in dependencies if node.repo and node.repo not in exclude
        }
        scores = [score for dep in repos if (score := study.score(dep)) is not None]
        if len(scores) >= minimum:
            yield (ecosystem, repo), group, scores, len(repos) - len(scores)


def hidden_risk(
    study: Study, minimum: int, only: set[RootKey] | None = None
) -> dict[tuple[str, str], tuple[int, int, int]]:
    """Count roots, roots with a low dependency and roots with half or more low."""
    groups: dict[tuple[str, str], list[tuple[int, int]]] = defaultdict(list)
    for ecosystem, group, scores, _ in root_dependency_scores(study, minimum, only):
        groups[ecosystem, group].append(
            (sum(score < LOW for score in scores), len(scores))
        )
    return {
        key: (
            len(roots),
            sum(low > 0 for low, _ in roots),
            sum(low * 2 >= n for low, n in roots),
        )
        for key, roots in groups.items()
    }


def print_hidden_risk_counts(
    groups: dict[tuple[str, str], tuple[int, int, int]],
    ecosystems: list[str],
    indent: str,
    prefix: str = "",
) -> None:
    for ecosystem in ecosystems:
        for label in ROOT_GROUPS:
            if (ecosystem, label) in groups:
                total, any_low, half = groups[ecosystem, label]
                print(
                    f"{indent}{prefix}{ecosystem} {label}: {total} roots. "
                    f"{any_low} have at least one low dependency repository, "
                    f"{half} have half or more of their dependency repositories low"
                )


def print_hidden_risk(study: Study, ecosystems: list[str]) -> None:
    print(
        f"\nLOW DEPENDENCIES BY ROOT SCORE: dependency repositories below {LOW}, "
        "grouped by the score of the root's own repository"
    )
    print(
        "  Each root is one repository. Only roots with a Scorecard score are counted."
    )
    for minimum in (1, 10):
        print(f"  roots with {minimum} or more scored dependency repositories:")
        print_hidden_risk_counts(hidden_risk(study, minimum), ecosystems, "    ")


def roots_by_ranking(study: Study) -> dict[str, set[RootKey]]:
    """Root repositories reached from the top downloads list and the top dependents list."""
    lists: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in study.sample:
        if row.rank_downloads is not None:
            lists[row.ecosystem, row.name].add("downloads")
        if row.rank_dependents is not None:
            lists[row.ecosystem, row.name].add("dependents")
    roots: dict[str, set[RootKey]] = {"downloads": set(), "dependents": set()}
    for ecosystem, name in study.trees:
        root = ecosystem, study.own[ecosystem, name] or "pkg:" + name
        for ranking in lists.get((ecosystem, name), ()):
            roots[ranking].add(root)
    return roots


def print_hidden_risk_by_ranking(study: Study, ecosystems: list[str]) -> None:
    print(
        "\nINHERITED RISK BY DOWNLOAD AND DEPENDENT-REPOSITORY RANKING: "
        "counts as above for roots with 10 or more scored dependency repositories"
    )
    print("  Each top list is counted separately. A root can appear in both lists.")
    for ranking, roots in roots_by_ranking(study).items():
        print_hidden_risk_counts(
            hidden_risk(study, 10, roots), ecosystems, "  ", f"{ranking} list, "
        )


def low_shares(
    study: Study,
    minimum: int,
    only: set[RootKey] | None = None,
    low: float = LOW,
    unscored: str = "exclude",
    exclude: frozenset[str] = frozenset(),
) -> dict[tuple[str, str], list[float]]:
    """Share of each root's scored dependency repositories that score below `low`.

    unscored="exclude" leaves repositories without a score out. "above" and "below"
    count them as at or above, or below, the cutoff, which bounds the effect of
    missing data.
    """
    shares: dict[tuple[str, str], list[float]] = defaultdict(list)
    for (ecosystem, _), group, scores, missing in keyed_root_scores(
        study, minimum, only, exclude
    ):
        weak = sum(score < low for score in scores)
        total = len(scores)
        if unscored != "exclude":
            total += missing
            weak += missing if unscored == "below" else 0
        shares[ecosystem, group].append(weak / total)
    return shares


def print_share_sensitivity(study: Study, ecosystems: list[str]) -> None:
    print(
        "\nSENSITIVITY: median share of low dependency repositories per root, "
        f"for roots with {ROOT_GROUPS[0]} and 10 or more scored dependency repositories"
    )
    print(
        "  The cutoff for low changes. Dependency repositories without a score are "
        "excluded, assumed at or above the cutoff, or assumed below it. n is the number of roots."
    )
    for low in (4.0, 5.0, 6.0):
        for unscored, label in UNSCORED_LABELS.items():
            shares = low_shares(study, 10, low=low, unscored=unscored)
            cells = []
            for ecosystem in ecosystems:
                values = shares.get((ecosystem, ROOT_GROUPS[0]))
                if values:
                    cells.append(
                        f"{ecosystem} {100 * median(values):.0f}% (n={len(values)})"
                    )
            prefix = f"  below {low:.0f}, unscored {label}:"
            print(f"{prefix:<50}" + "   ".join(cells))


def print_share_by_ranking(study: Study, ecosystems: list[str]) -> None:
    print(
        "\nMEDIAN SHARE OF LOW DEPENDENCY REPOSITORIES PER ROOT: for each root, "
        "the share of its scored dependency repositories below 5, then the median over roots"
    )
    print(
        "  Intervals are a bootstrap 95% interval for the median share and a Wilson 95% "
        "interval for roots with a low dependency repository."
    )
    print(
        "  Both assume independent roots. Roots can share dependencies, so read them as rough."
    )
    rankings: dict[str, set[RootKey] | None] = {"all roots": None}
    rankings.update(
        {f"{name} list": roots for name, roots in roots_by_ranking(study).items()}
    )
    for minimum in (5, 10):
        print(f"  roots with {minimum} or more scored dependency repositories:")
        for ranking, roots in rankings.items():
            shares = low_shares(study, minimum, roots)
            for ecosystem in ecosystems:
                for label in ROOT_GROUPS:
                    values = shares.get((ecosystem, label))
                    if not values:
                        continue
                    lo, hi = bootstrap_median(values)
                    anylow = sum(v > 0 for v in values)
                    wlo, whi = wilson(anylow, len(values))
                    print(
                        f"    {ranking}, {ecosystem} {label}: {len(values)} roots, "
                        f"median share {100 * median(values):.0f}% "
                        f"(interval {100 * lo:.0f}-{100 * hi:.0f}%), "
                        f"{anylow} roots have a low dependency repository "
                        f"({100 * anylow / len(values):.0f}%, "
                        f"interval {100 * wlo:.0f}-{100 * whi:.0f}%)"
                    )


def shared_weak_points(study: Study, repositories_only: bool = False) -> RankedRepos:
    """List low repositories with the roots that reach them, most shared first.

    A package with no linked repository is a root of its own. With repositories_only
    those roots are left out, so the count is distinct root repositories.
    """
    roots_by_repo: dict[str, set[RootKey]] = defaultdict(set)
    for root, dependencies in study.root_dependencies.items():
        if repositories_only and root[1].startswith("pkg:"):
            continue
        for node in dependencies:
            score = study.score(node.repo)
            if score is not None and score < LOW:
                roots_by_repo[node.repo].add(root)
    return sorted(roots_by_repo.items(), key=lambda item: (-len(item[1]), item[0]))


def print_shared_weak_points(study: Study, ranked: RankedRepos) -> None:
    print(
        "\nMOST SHARED LOW DEPENDENCY REPOSITORIES: low repositories that appear "
        "under the most distinct root repositories (a package with no linked repository is not counted)"
    )
    links = sum(len(roots) for _, roots in ranked)
    print(
        f"  {len(ranked)} distinct low repositories, "
        f"{links} links between a root and a low repository"
    )
    print("  most shared first (roots, score, repository):")
    for repo, roots in ranked[:10]:
        print(f"  {len(roots):3d} roots  {study.score(repo)}  {repo}")
    print(
        f"  the 10 most shared account for {sum(len(roots) for _, roots in ranked[:10])} of {links} links"
    )
    print(
        f"  repositories under 2 or more roots: {sum(len(roots) >= 2 for _, roots in ranked)} of {len(ranked)}"
    )


def why_low(
    study: Study, ranked: RankedRepos, top: int = 10
) -> list[tuple[str, int, float, list[str]]]:
    """List root count, score and zero-scoring checks for the most shared low repositories."""
    rows = []
    for repo, roots in ranked[:top]:
        checks = study.repos[repo].checks_json
        zeros = sorted(name for name, value in checks.items() if value == 0)
        rows.append((repo, len(roots), study.score(repo), zeros))
    return rows


def print_why_low(study: Study, ranked: RankedRepos) -> None:
    print("\nCHECKS SCORING 0 IN THE 10 MOST SHARED LOW REPOSITORIES")
    rows = why_low(study, ranked)
    counts: dict[str, int] = defaultdict(int)
    maintained = 0
    for repo, roots, score, zeros in rows:
        checks = study.repos[repo].checks_json
        maintained += checks.get("Maintained", -1) >= 5
        for name in zeros:
            counts[name] += 1
        print(
            f"  {roots:3d} roots  {score:.1f}  {repo}  zero-score checks: {', '.join(zeros) or 'none'}"
        )
    common = ", ".join(
        f"{name} {n}" for name, n in sorted(counts.items(), key=lambda kv: -kv[1])
    )
    print(
        f"  Maintained check score 5 or more: {maintained} of {len(rows)} repositories"
    )
    print(
        f"  number of repositories scoring 0 on each check, out of these {len(rows)}: {common}"
    )


def advisory_groups(study: Study) -> dict[str, tuple[int, int]]:
    """Count dependency package versions with OSV results and with an advisory, by repository score."""
    versions = {
        node.package_key: (node.repo, node.osv_advisories)
        for node in study.nodes
        if study.is_inherited(node) and node.osv_advisories is not None
    }
    groups: dict[str, list[int]] = defaultdict(list)
    for repo, count in versions.values():
        score = study.score(repo)
        if score is None:
            label = NO_SCORE_GROUP
        elif score < LOW:
            label = LOW_GROUP
        else:
            label = HIGH_GROUP
        groups[label].append(count)
    return {
        label: (len(counts), sum(count > 0 for count in counts))
        for label, counts in groups.items()
    }


def advisory_roots(
    study: Study, minimum: int = 10
) -> dict[tuple[str, str], tuple[int, int]]:
    """Count roots with OSV results for enough distinct versions, and those with an advisory."""
    by_root_group: dict[tuple[str, str], list[bool]] = defaultdict(list)
    for (ecosystem, repo), dependencies in study.root_dependencies.items():
        label = study.root_group(repo)
        if label is None:
            continue
        versions = {
            (node.name, node.version): node.osv_advisories
            for node in dependencies
            if node.osv_advisories is not None
        }
        if len(versions) >= minimum:
            by_root_group[ecosystem, label].append(any(versions.values()))
    return {key: (len(roots), sum(roots)) for key, roots in by_root_group.items()}


def print_advisories(study: Study, ecosystems: list[str]) -> None:
    print(
        "\nOSV ADVISORIES: advisories on the exact dependency package versions, "
        "not whether the code is reachable"
    )
    groups = advisory_groups(study)
    for label in (LOW_GROUP, HIGH_GROUP, NO_SCORE_GROUP):
        total, affected = groups.get(label, (0, 0))
        print(
            f"  {label}: {total} package versions, {affected} with at least one advisory"
        )

    print("  roots with OSV results for 10 or more distinct dependency versions:")
    roots = advisory_roots(study)
    for ecosystem in ecosystems:
        for label in ROOT_GROUPS:
            if (ecosystem, label) in roots:
                total, affected = roots[ecosystem, label]
                lo, hi = wilson(affected, total)
                print(
                    f"    {ecosystem} {label}: {total} roots, {affected} with an advisory "
                    f"on at least one dependency version ({100 * affected / total:.0f}%, interval {100 * lo:.0f}-{100 * hi:.0f}%)"
                )


# Scorecard's risk weights. The aggregate is the weighted mean of the checks that ran (score 0 to 10).
# These reproduce the API's aggregate exactly for every scored repository in the snapshots.
CHECK_WEIGHTS = {
    "Dangerous-Workflow": 10.0,
    **dict.fromkeys(
        (
            "Binary-Artifacts",
            "Branch-Protection",
            "Code-Review",
            "Dependency-Update-Tool",
            "Maintained",
            "Signed-Releases",
            "Token-Permissions",
            "Vulnerabilities",
        ),
        7.5,
    ),
    **dict.fromkeys(
        ("Fuzzing", "Packaging", "Pinned-Dependencies", "SAST", "Security-Policy"), 5.0
    ),
    **dict.fromkeys(("CI-Tests", "CII-Best-Practices", "Contributors", "License"), 2.5),
}


def aggregate(checks: dict[str, int], rounded: bool = True) -> float | None:
    """Scorecard's aggregate score from individual check scores.

    Returns None when no check ran or when a check with a numeric score has no known
    weight, so an incomplete reconstruction can never pass for the published score.
    """
    if any(v >= 0 and c not in CHECK_WEIGHTS for c, v in checks.items()):
        return None
    ran = {c: v for c, v in checks.items() if v >= 0}
    total = sum(CHECK_WEIGHTS[c] for c in ran)
    if not total:
        return None
    mean = sum(CHECK_WEIGHTS[c] * v for c, v in ran.items()) / total
    return round(mean, 1) if rounded else mean


def weak_dependency_repos(study: Study, ecosystem: str) -> set[str]:
    """Distinct dependency repositories below LOW under roots of one ecosystem."""
    return {
        node.repo
        for (eco, _), dependencies in study.root_dependencies.items()
        if eco == ecosystem
        for node in dependencies
        if node.repo and (score := study.score(node.repo)) is not None and score < LOW
    }


@dataclass
class OneCheckSimulation:
    weak: int
    reproduced: int
    lifted_any: int
    lifted_any_unrounded: int
    lifted: dict[str, int]
    eligible: dict[str, int]
    branch_protection_inconclusive: int


def one_check_fix(study: Study, ecosystem: str) -> OneCheckSimulation:
    """Score simulation for weak dependency repositories: set one check that ran to 10.

    Every other check keeps its published score and the set of checks that ran stays the
    same. A repository counts as lifted when the published (one-decimal) aggregate would
    reach LOW. Repositories whose aggregate the weights do not reproduce are skipped.
    """
    weak = weak_dependency_repos(study, ecosystem)
    result = OneCheckSimulation(
        len(weak), 0, 0, 0, defaultdict(int), defaultdict(int), 0
    )
    for repo in weak:
        checks = study.repos[repo].checks_json
        if aggregate(checks) != study.score(repo):
            continue
        result.reproduced += 1
        result.branch_protection_inconclusive += checks.get("Branch-Protection", -1) < 0
        lifted = lifted_unrounded = False
        for check, value in checks.items():
            if not 0 <= value < 10:
                continue
            result.eligible[check] += 1
            raised = {**checks, check: 10}
            if (aggregate(raised) or 0.0) >= LOW:
                result.lifted[check] += 1
                lifted = True
            if (aggregate(raised, rounded=False) or 0.0) >= LOW:
                lifted_unrounded = True
        result.lifted_any += lifted
        result.lifted_any_unrounded += lifted_unrounded
    result.lifted = dict(sorted(result.lifted.items(), key=lambda kv: (-kv[1], kv[0])))
    result.eligible = dict(result.eligible)
    return result


def print_one_check_fix(study: Study, ecosystems: list[str]) -> None:
    print(
        f"\nONE-CHECK SCORE SIMULATION: weak dependency repositories (below {LOW}) whose published aggregate "
        f"would reach {LOW} if one check that ran scored 10, with every other check and the set of checks unchanged. "
        "This is score arithmetic, not a measured fix: a 10 can take several changes and one change can move several checks."
    )
    for ecosystem in ecosystems:
        sim = one_check_fix(study, ecosystem)
        if not sim.weak:
            continue
        print(
            f"  {ecosystem}: {sim.weak} weak repositories, aggregate reproduced from the checks for {sim.reproduced}, "
            f"{sim.lifted_any} reach {LOW} with one check ({sim.lifted_any_unrounded} using the unrounded aggregate)"
        )
        print(
            f"    Branch-Protection did not run (-1 or absent) for {sim.branch_protection_inconclusive} of them, "
            "so its row covers only repositories where it ran"
        )
        for check, count in list(sim.lifted.items())[:8]:
            print(
                f"    {check:24s}{count:5d} of {sim.eligible[check]:5d} where it ran below 10 "
                f"({100 * count / sim.reproduced:.0f}% of reproduced)"
            )


def own_score_relation(
    study: Study, minimum: int = 10
) -> dict[str, tuple[int, float | None, dict[int, tuple[int, float]]]]:
    """Per ecosystem: roots, rank correlation of own score with the low share, median low share by score band."""
    pairs: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for (ecosystem, repo), dependencies in study.root_dependencies.items():
        own = study.score(repo)
        if own is None:
            continue
        repos = {node.repo for node in dependencies if node.repo}
        scores = [s for dep in repos if (s := study.score(dep)) is not None]
        if len(scores) >= minimum:
            pairs[ecosystem].append((own, sum(s < LOW for s in scores) / len(scores)))
    out = {}
    for ecosystem, rows in pairs.items():
        bands: dict[int, list[float]] = defaultdict(list)
        for own, share in rows:
            bands[min(int(own), 9)].append(share)
        out[ecosystem] = (
            len(rows),
            spearman([o for o, _ in rows], [s for _, s in rows]),
            {b: (len(v), median(v)) for b, v in sorted(bands.items())},
        )
    return out


def print_own_score_relation(study: Study, ecosystems: list[str]) -> None:
    print(
        "\nOWN SCORE AND DEPENDENCIES: roots with 10 or more scored dependency repositories, "
        f"Spearman correlation of the root's own score with its share of dependency repositories below {LOW}, "
        "and the median share for each band of own score"
    )
    relation = own_score_relation(study)
    for ecosystem in ecosystems:
        if ecosystem not in relation:
            continue
        roots, rho, bands = relation[ecosystem]
        rho_text = "n/a" if rho is None else f"{rho:.2f}"
        band_text = ", ".join(
            f"{b} to {b + 1}: {100 * m:.0f}% ({n})" for b, (n, m) in bands.items()
        )
        print(f"  {ecosystem}: {roots} roots, Spearman {rho_text}")
        print(f"    {band_text}")


def indirect_only_shares(study: Study, minimum: int = 5) -> dict[str, list[float]]:
    """Per root: the share of its low dependency repositories reached only through indirect dependencies."""
    shares: dict[str, list[float]] = defaultdict(list)
    for (ecosystem, repo), dependencies in study.root_dependencies.items():
        if study.score(repo) is None:
            continue
        direct = {n.repo for n in dependencies if n.repo and n.relation == "DIRECT"}
        indirect = {n.repo for n in dependencies if n.repo and n.relation == "INDIRECT"}
        low = {
            n.repo
            for n in dependencies
            if n.repo and (s := study.score(n.repo)) is not None and s < LOW
        }
        if len(low) >= minimum:
            shares[ecosystem].append(len(low & (indirect - direct)) / len(low))
    return shares


def print_indirect_only(study: Study, ecosystems: list[str]) -> None:
    print(
        "\nDEPTH: for scored roots with 5 or more low dependency repositories, the share of them reached only "
        "through indirect dependencies (median over roots)"
    )
    shares = indirect_only_shares(study)
    for ecosystem in ecosystems:
        if shares.get(ecosystem):
            values = shares[ecosystem]
            print(
                f"  {ecosystem}: {len(values)} roots, median {100 * median(values):.0f}%"
            )


def hub_sensitivity(
    study: Study, ecosystem: str, hubs: int = 10, minimum: int = 10
) -> tuple[list[str], tuple[int, float | None], tuple[int, float | None]]:
    """Median weak share with and without the most shared weak repositories.

    Returns the removed repositories, then (roots, median) for the well scored group
    before and after removing the `hubs` weak repositories that sit under the most roots
    of this ecosystem. Roots that fall below the minimum after removal drop out.
    """
    reach = {
        repo: sum(root[0] == ecosystem for root in roots)
        for repo, roots in shared_weak_points(study, repositories_only=True)
    }
    ranked = sorted(
        (repo for repo, n in reach.items() if n), key=lambda repo: (-reach[repo], repo)
    )
    removed = ranked[:hubs]
    group = ROOT_GROUPS[0]
    before = low_shares(study, minimum).get((ecosystem, group), [])
    after = low_shares(study, minimum, exclude=frozenset(removed)).get(
        (ecosystem, group), []
    )
    return (
        removed,
        (len(before), median(before) if before else None),
        (len(after), median(after) if after else None),
    )


def print_hub_sensitivity(study: Study, ecosystems: list[str]) -> None:
    print(
        f"\nSHARED REPOSITORIES REMOVED: median share of low dependency repositories for roots with {ROOT_GROUPS[0]}, "
        "before and after leaving the 10 most shared low repositories out of every root's dependencies. "
        "Roots share dependencies, so the bootstrap intervals above are rough. This shows how much of the result a few hubs carry."
    )
    for ecosystem in ecosystems:
        removed, (n0, m0), (n1, m1) = hub_sensitivity(study, ecosystem)
        if m0 is None:
            continue
        after = "n/a" if m1 is None else f"{100 * m1:.0f}%"
        print(
            f"  {ecosystem}: {n0} roots, median {100 * m0:.0f}% before, {n1} roots, median {after} after"
        )
        print(f"    removed: {', '.join(removed)}")


def advisory_versions(
    study: Study, ecosystem: str
) -> dict[str, list[tuple[float, bool]]]:
    """Dependency package versions with a repository score and an OSV result, grouped by repository.

    Each version is counted once. A version seen first without a score or an OSV result is
    kept for a later complete record of the same version.
    """
    by_repo: dict[str, dict[tuple[str, str, str], tuple[float, bool]]] = defaultdict(
        dict
    )
    for node in study.nodes:
        key = node.package_key
        if key[0] != ecosystem or not node.repo or not study.is_inherited(node):
            continue
        score = study.score(node.repo)
        if score is None or node.osv_advisories is None:
            continue
        by_repo[node.repo].setdefault(key, (score, node.osv_advisories > 0))
    return {repo: list(versions.values()) for repo, versions in by_repo.items()}


def _odds_ratio(repos: list[list[tuple[float, bool]]]) -> float | None:
    a = b = c = d = 0
    for versions in repos:
        for score, advisory in versions:
            if score < LOW:
                a += advisory
                b += not advisory
            else:
                c += advisory
                d += not advisory
    return (a * d) / (b * c) if b and c else None


def advisory_association(
    study: Study, ecosystem: str, rounds: int = 1000, seed: int = 2027
) -> tuple[tuple[int, int], tuple[int, int], float | None, tuple[float, float] | None]:
    """Advisory rate of dependency package versions by their repository's score.

    Returns (versions, with advisory) for repositories below LOW and for LOW or more, the
    odds ratio of an advisory for a low repository against a higher one, and a 95% interval.
    The interval resamples whole repositories with all their versions, because versions of
    one repository share its score and are not independent.
    """
    by_repo = advisory_versions(study, ecosystem)
    repos = list(by_repo.values())
    low = [0, 0]
    high = [0, 0]
    for versions in repos:
        for score, advisory in versions:
            group = low if score < LOW else high
            group[0] += 1
            group[1] += advisory
    ratio = _odds_ratio(repos)
    interval = None
    if ratio is not None:
        rng = random.Random(seed)
        draws = sorted(
            value
            for _ in range(rounds)
            if (value := _odds_ratio(rng.choices(repos, k=len(repos)))) is not None
        )
        if len(draws) >= rounds // 2:
            interval = (
                draws[int(0.025 * len(draws))],
                draws[int(0.975 * len(draws)) - 1],
            )
    return (low[0], low[1]), (high[0], high[1]), ratio, interval


def print_advisory_association(study: Study, ecosystems: list[str]) -> None:
    print(
        f"\nADVISORIES AND REPOSITORY SCORE: share of dependency package versions with an OSV advisory, "
        f"by whether their repository scores below {LOW}, with the odds ratio (low against {LOW} or more) "
        "and a 95% interval from resampling whole repositories. Not adjusted for package age or popularity."
    )
    for ecosystem in ecosystems:
        (n_low, k_low), (n_high, k_high), ratio, interval = advisory_association(
            study, ecosystem
        )
        if not n_low or not n_high:
            continue
        ratio_text = (
            "odds ratio n/a"
            if ratio is None or interval is None
            else f"odds ratio {ratio:.2f} [{interval[0]:.2f} to {interval[1]:.2f}]"
        )
        print(
            f"  {ecosystem}: {k_low} of {n_low} ({100 * k_low / n_low:.1f}%) below {LOW}, "
            f"{k_high} of {n_high} ({100 * k_high / n_high:.1f}%) at {LOW} or more, {ratio_text}"
        )


ROOT_CUTS = (6.0, 7.0, 8.0)
MINIMUMS = (5, 10, 20)


def choice_sensitivity(
    study: Study,
    ecosystem: str,
    cuts: tuple[float, ...] = ROOT_CUTS,
    minimums: tuple[int, ...] = MINIMUMS,
) -> dict[tuple[float, int], tuple[int, float | None]]:
    """Median weak share for each root cutoff and minimum number of scored dependency repositories.

    The weak cutoff stays at LOW and unscored repositories are left out. Returns the number of
    roots and the median for every combination.
    """
    out: dict[tuple[float, int], tuple[int, float | None]] = {}
    shares: list[tuple[float, int, float]] = []
    for (eco, repo), dependencies in study.root_dependencies.items():
        own = study.score(repo)
        if eco != ecosystem or own is None:
            continue
        repos = {node.repo for node in dependencies if node.repo}
        scores = [score for dep in repos if (score := study.score(dep)) is not None]
        if scores:
            shares.append(
                (own, len(scores), sum(score < LOW for score in scores) / len(scores))
            )
    for cut in cuts:
        for minimum in minimums:
            values = [share for own, n, share in shares if own >= cut and n >= minimum]
            out[cut, minimum] = (len(values), median(values) if values else None)
    return out


def print_choice_sensitivity(study: Study, ecosystems: list[str]) -> None:
    print(
        f"\nOTHER CHOICES: median share of low dependency repositories (below {LOW}) per root, for each cutoff "
        "of the root's own score and each minimum number of scored dependency repositories. "
        "Unscored repositories are excluded. n is the number of roots."
    )
    for ecosystem in ecosystems:
        results = choice_sensitivity(study, ecosystem)
        if not any(value for _, value in results.values()):
            continue
        for cut in ROOT_CUTS:
            cells = "   ".join(
                f"min {minimum}: "
                + (
                    "n/a"
                    if results[cut, minimum][1] is None
                    else f"{100 * results[cut, minimum][1]:.0f}% (n={results[cut, minimum][0]})"
                )
                for minimum in MINIMUMS
            )
            print(f"  {ecosystem}, own score {cut:g} or more: {cells}")
