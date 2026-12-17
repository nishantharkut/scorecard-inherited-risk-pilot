from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from statistics import mean, median

from ..ecosystems import REGISTRIES
from ..stats import spearman
from .risk import (
    print_advisories,
    print_advisory_association,
    print_choice_sensitivity,
    print_common_gaps,
    print_hidden_risk,
    print_hidden_risk_by_ranking,
    print_hub_sensitivity,
    print_indirect_only,
    print_one_check_fix,
    print_own_score_relation,
    print_share_by_ranking,
    print_share_sensitivity,
    print_shared_weak_points,
    print_why_low,
    shared_weak_points,
)
from .study import LOW, ROOT_GROUPS, Study

CORE_CHECKS = ("Maintained", "Code-Review", "Security-Policy")
# Six months before the first snapshot (2026-12-14), used for every snapshot.
SCAN_AGE_CUTOFF = "2026-06-14"
TOP = 100
COHORTS = ("downloads only", "dependents only", "both")
STATUS_LABELS = {
    "scored": "scored",
    "scored_via_slash": "scored after retrying with a trailing slash",
    "scored_via_canonical_name": "scored after retrying with the exact GitHub name",
    "no_result": "no Scorecard result",
    "no_repo": "repository not found on GitHub",
    "error": "lookup failed",
}


def sampling_sizes(study: Study) -> dict[tuple[str, str], list[int]]:
    """List dependency counts per resolved tree, by ecosystem and top-list cohort."""
    sizes: dict[tuple[str, str], list[int]] = defaultdict(list)
    for row in study.sample:
        key = row.ecosystem, row.name
        if key not in study.trees:
            continue
        downloads = row.rank_downloads is not None and row.rank_downloads <= TOP
        dependents = row.rank_dependents is not None and row.rank_dependents <= TOP
        if downloads or dependents:
            cohort = COHORTS[2 if downloads and dependents else 0 if downloads else 1]
            sizes[row.ecosystem, cohort].append(
                sum(node.relation != "SELF" for node in study.trees[key])
            )
    return sizes


def print_sampling(study: Study, ecosystems: list[str]) -> None:
    print(
        f"SAMPLING: resolved trees among the top {TOP} in each available ranking "
        "(downloads and dependent repositories)"
    )
    sizes = sampling_sizes(study)
    for ecosystem in ecosystems:
        groups = {cohort: sizes.get((ecosystem, cohort), []) for cohort in COHORTS}
        counts = ", ".join(
            f"{cohort} {len(group)}" for cohort, group in groups.items() if group
        )
        print(
            f"  {ecosystem}: {sum(map(len, groups.values()))} resolved trees ({counts})"
        )
        for cohort, group in groups.items():
            if group:
                print(
                    f"    {cohort}: median {median(group)} dependencies per tree, "
                    f"{sum(size <= 5 for size in group)} of {len(group)} trees have 5 or fewer"
                )


def missing_data(study: Study) -> tuple[Counter[str], int, int]:
    """Count Scorecard lookup statuses and tree entries with no GitHub repository."""
    dependencies = [node for node in study.nodes if node.relation != "SELF"]
    return (
        Counter(repo.status for repo in study.repos.values()),
        sum(not node.repo for node in dependencies),
        len(dependencies),
    )


def print_missing_data(study: Study) -> None:
    statuses, unlinked, dependencies = missing_data(study)
    print("\nMISSING DATA: Scorecard lookup outcomes for the distinct repositories")
    for status in [*STATUS_LABELS, *sorted(set(statuses) - set(STATUS_LABELS))]:
        if status in statuses:
            print(f"  {STATUS_LABELS.get(status, status)}: {statuses[status]}")
    print(f"  tree entries with no GitHub repo: {unlinked} of {dependencies}")


def relation_counts(
    study: Study, ecosystems: list[str]
) -> dict[tuple[str, str], tuple[int, int]]:
    """Count scored dependency repositories and low ones, by ecosystem and relation."""
    repos: dict[tuple[str, str], set[str]] = defaultdict(set)
    for node in study.nodes:
        if study.is_inherited(node) and node.repo:
            repos[node.ecosystem, node.relation].add(node.repo)
    counts = {}
    for ecosystem in ecosystems:
        for relation in ("DIRECT", "INDIRECT"):
            scores = [
                score
                for repo in repos[ecosystem, relation]
                if (score := study.score(repo)) is not None
            ]
            if scores:
                counts[ecosystem, relation] = (
                    len(scores),
                    sum(score < LOW for score in scores),
                )
    return counts


def print_relations(study: Study, ecosystems: list[str]) -> None:
    print(
        "\nDIRECT AND INDIRECT DEPENDENCIES: distinct dependency repositories "
        f"below {LOW}, the root's own repository left out"
    )
    for (ecosystem, relation), (scored, low) in relation_counts(
        study, ecosystems
    ).items():
        print(
            f"  {ecosystem} {relation.lower()} dependency repositories: {scored} scored, "
            f"{low} below {LOW} ({100 * low / scored:.0f}%)"
        )


def comparability(study: Study) -> dict[str, float | int | None]:
    """Compare aggregate scores with the mean of the core checks."""
    scored = [repo for repo in study.repos.values() if repo.status.startswith("scored")]
    check_sets = {
        frozenset(check for check, score in repo.checks_json.items() if score >= 0)
        for repo in scored
    }
    aggregate, core = [], []
    for repo in scored:
        checks = repo.checks_json
        if repo.score is not None and all(
            checks.get(check, -1) >= 0 for check in CORE_CHECKS
        ):
            aggregate.append(repo.score)
            core.append(mean(checks[check] for check in CORE_CHECKS))
    return {
        "scored": len(scored),
        "check_sets": len(check_sets),
        "with_core_checks": len(aggregate),
        "spearman": spearman(aggregate, core),
        "below_low_on_one_score": sum(
            (a < LOW) != (c < LOW) for a, c in zip(aggregate, core)
        ),
    }


def scan_age(study: Study) -> dict[str, object]:
    """Count Scorecard versions, scan dates and scans before the fixed cutoff."""
    scored = [repo for repo in study.repos.values() if repo.status.startswith("scored")]
    dates = [repo.scorecard_date for repo in scored if repo.scorecard_date]
    return {
        "scored": len(scored),
        "versions": len({repo.scorecard_version.split("-")[0] for repo in scored}),
        "oldest": min(dates, default="n/a"),
        "before_cutoff": sum(date < SCAN_AGE_CUTOFF for date in dates),
        "no_date": len(scored) - len(dates),
    }


def print_comparability(study: Study) -> None:
    result = comparability(study)
    print(
        "\nSCORE COMPARABILITY: Scorecard aggregate scores rest on different sets of checks"
    )
    print(
        f"  {result['scored']} scored repositories, {result['check_sets']} different sets of scored checks"
    )
    print(
        f"  three-check score = mean of {', '.join(CORE_CHECKS)}, "
        f"for the {result['with_core_checks']} repositories that have all three"
    )
    rho = result["spearman"]
    print(
        "  Spearman correlation between the aggregate score and the three-check score: "
        + (f"{rho:.2f}" if rho is not None else "n/a")
    )
    flips, total = result["below_low_on_one_score"], result["with_core_checks"]
    share = f"{100 * flips / total:.0f}%" if total else "n/a"
    print(
        f"  {flips} of {total} repositories change their below-{LOW} classification "
        f"when the aggregate score is replaced by the three-check score ({share})"
    )


def print_scan_age(study: Study) -> None:
    result = scan_age(study)
    print("\nSCAN AGE AND VERSION")
    print(
        f"  Scorecard versions: {result['versions']}  oldest scan: {result['oldest']}"
    )
    print(
        f"  scans before {SCAN_AGE_CUTOFF} (the same cutoff for every snapshot): "
        f"{result['before_cutoff']} of {result['scored']}"
    )
    print(f"  scans with no date: {result['no_date']} of {result['scored']}")


def analyze(folder: Path, only: Sequence[str] = ()) -> None:
    """Print the findings report for one study snapshot."""
    study = Study.load(folder)
    present = {node.ecosystem for node in study.nodes}
    ecosystems = [
        eco for eco in REGISTRIES if eco in present and (not only or eco in only)
    ]
    print("READING THIS REPORT")
    print(
        "  A root is the repository behind a sampled package. Packages in one repository count as one root."
    )
    print(
        "  A dependency repository is the repository behind a direct or indirect dependency of a root."
    )
    print(
        f"  Low means a Scorecard score below {LOW}. Roots are grouped by the score of their own "
        f'repository: "{ROOT_GROUPS[0]}" and "{ROOT_GROUPS[1]}".\n'
    )
    print_sampling(study, ecosystems)
    print_missing_data(study)
    print_common_gaps(study, ecosystems)
    print_hidden_risk(study, ecosystems)
    print_hidden_risk_by_ranking(study, ecosystems)
    print_share_by_ranking(study, ecosystems)
    print_share_sensitivity(study, ecosystems)
    print_hub_sensitivity(study, ecosystems)
    print_choice_sensitivity(study, ecosystems)
    ranked = shared_weak_points(study, repositories_only=True)
    print_shared_weak_points(study, ranked)
    print_why_low(study, ranked)
    print_advisories(study, ecosystems)
    print_advisory_association(study, ecosystems)
    print_relations(study, ecosystems)
    print_indirect_only(study, ecosystems)
    print_own_score_relation(study, ecosystems)
    print_one_check_fix(study, ecosystems)
    print_comparability(study)
    print_scan_age(study)
