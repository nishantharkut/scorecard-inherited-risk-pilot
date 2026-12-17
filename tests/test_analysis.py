from pathlib import Path
from runpy import run_path

import pytest

from bear_pilot.analysis import missing_data, print_missing_data
from bear_pilot.analysis.risk import (
    advisory_association,
    advisory_groups,
    aggregate,
    choice_sensitivity,
    common_gaps,
    hidden_risk,
    hub_sensitivity,
    indirect_only_shares,
    low_shares,
    one_check_fix,
    own_score_relation,
    roots_by_ranking,
    shared_weak_points,
    why_low,
)
from bear_pilot.analysis.study import Study
from bear_pilot.io import RepoRow
from bear_pilot.stats import bootstrap_median, spearman, wilson


@pytest.fixture
def study(tmp_path: Path) -> Study:
    (tmp_path / "sample.csv").write_text(
        "ecosystem,name,version,rank_downloads,rank_dependents\nnpm,first,1,1,\n",
        encoding="utf-8",
    )
    (tmp_path / "nodes.csv").write_text(
        "root,ecosystem,relation,name,version,repo,osv_advisories\n"
        "first,npm,SELF,first,1,github.com/a/mono,0\n"
        "first,npm,DIRECT,sibling,1,github.com/a/mono,2\n"
        "first,npm,DIRECT,low,1,github.com/a/low,1\n"
        "first,npm,DIRECT,unknown,1,,1\n"
        "second,npm,SELF,second,1,github.com/a/mono,0\n"
        "second,npm,INDIRECT,low,1,github.com/a/low,1\n"
        "other,npm,SELF,other,1,github.com/a/other,0\n"
        "other,npm,DIRECT,low,1,github.com/a/low,1\n"
        "other,npm,DIRECT,unscored,1,github.com/a/unscored,0\n",
        encoding="utf-8",
    )
    (tmp_path / "repos.csv").write_text(
        "repo,status,score,scorecard_date,scorecard_version,checks_json\n"
        'github.com/a/mono,scored,7,,,"{""Maintained"": 10, ""Webhooks"": -1}"\n'
        'github.com/a/low,scored_via_slash,4,,,"{""Maintained"": 0}"\n'
        'github.com/a/other,scored_via_canonical_name,6,,,"{""Maintained"": -1}"\n'
        "github.com/a/unscored,no_result,,,,{}\n"
        "github.com/a/gone,no_repo,,,,{}\n",
        encoding="utf-8",
    )
    return Study.load(tmp_path)


def test_missing_data(study: Study):
    statuses, unlinked, total = missing_data(study)
    assert statuses == {
        "scored": 1,
        "scored_via_slash": 1,
        "scored_via_canonical_name": 1,
        "no_result": 1,
        "no_repo": 1,
    }
    assert (unlinked, total) == (1, 6)


def test_lookup_error_stays_separate_from_confirmed_absence(study, tmp_path, capsys):
    repo = "github.com/a/failed"
    study.repos[repo] = RepoRow(repo, "error", None, "", "", {})
    assert study.score(repo) is None

    print_missing_data(study)
    output = capsys.readouterr().out
    assert "lookup failed: 1" in output
    assert "no Scorecard result: 1" in output

    site = run_path(str(Path(__file__).resolve().parents[1] / "tools/site_data.py"))
    assert site["STATUS_LABELS"][site["status_code"](study, repo)] == "lookup error"
    missing = site["missing"](study, "fixture", "Fixture", tmp_path)
    assert ["lookup error", 1] in missing["parts"]
    assert ["no Scorecard result", 1] in missing["parts"]


def test_q1_uses_distinct_repositories_and_applicable_scores(study: Study):
    assert common_gaps(study, ["npm"]) == [
        ("Maintained", {"npm": (1, 2)}),
        ("Webhooks", {"npm": (0, 0)}),
    ]


def test_own_repository_is_excluded(study: Study):
    inherited = study.root_dependencies["npm", "github.com/a/mono"]
    assert {node.name for node in inherited} == {"low", "unknown"}


@pytest.mark.parametrize("additional_repos", [8, 9])
def test_q2_merges_monorepo_dependencies_before_applying_both_minimums(
    study: Study,
    tmp_path: Path,
    additional_repos: int,
):
    nodes = tmp_path / "nodes.csv"
    repos = tmp_path / "repos.csv"
    with (
        nodes.open("a", encoding="utf-8") as node_file,
        repos.open("a", encoding="utf-8") as repo_file,
    ):
        for index in range(additional_repos):
            repo = f"github.com/a/dep-{index}"
            root = "first" if index < 4 else "second"
            node_file.write(f"{root},npm,DIRECT,dep-{index},1,{repo},0\n")
            repo_file.write(f"{repo},scored,5,,,{{}}\n")
    merged = Study.load(tmp_path)
    assert hidden_risk(merged, 1) == {
        ("npm", "root score 7 or more"): (1, 1, 0),
        ("npm", "root score below 7"): (1, 1, 1),
    }
    expected = (
        {("npm", "root score 7 or more"): (1, 1, 0)} if additional_repos == 9 else {}
    )
    assert hidden_risk(merged, 10) == expected


def test_q2_can_be_restricted_to_one_sample_ranking(study: Study):
    roots = roots_by_ranking(study)
    assert roots == {"downloads": {("npm", "github.com/a/mono")}, "dependents": set()}
    assert hidden_risk(study, 1, roots["downloads"]) == {
        ("npm", "root score 7 or more"): (1, 1, 1)
    }
    assert hidden_risk(study, 1, roots["dependents"]) == {}


def test_q3_counts_root_repositories(study: Study):
    assert shared_weak_points(study) == [
        (
            "github.com/a/low",
            {("npm", "github.com/a/mono"), ("npm", "github.com/a/other")},
        )
    ]


def test_osv_deduplicates_versions_and_excludes_own_repo(study: Study):
    assert advisory_groups(study) == {
        "dependency repository below 5.0": (1, 1),
        "no repository or no score": (2, 1),
    }


def test_spearman_averages_tied_ranks():
    # Ranks are [1.5, 1.5, 3, 4] and [1, 3.5, 2, 3.5].
    # Cross-products of deviations from 2.5 sum to 1.75. Each sum of squares is 4.5.
    assert spearman([10, 10, 20, 30], [10, 30, 20, 30]) == pytest.approx(7 / 18)
    assert spearman([1, 1], [1, 2]) is None


def test_low_shares_per_root(study: Study):
    assert low_shares(study, 1) == {
        ("npm", "root score 7 or more"): [1.0],
        ("npm", "root score below 7"): [1.0],
    }


def test_why_low_lists_zero_checks_of_most_shared(study: Study):
    assert why_low(study, shared_weak_points(study)) == [
        ("github.com/a/low", 2, 4.0, ["Maintained"])
    ]


def test_wilson_interval_bounds():
    lo, hi = wilson(5, 7)
    assert 0.35 < lo < 0.37 and 0.91 < hi < 0.93
    assert wilson(0, 0) == (0.0, 1.0)


def test_bootstrap_median_is_seeded_and_brackets_the_median():
    values = [0.1, 0.2, 0.3, 0.4, 0.9]
    interval = bootstrap_median(values)
    assert interval == bootstrap_median(values)
    lo, hi = interval
    assert lo <= 0.3 <= hi


def test_low_shares_bounds_unscored_repositories(study: Study):
    # root "other" has one low and one unscored dependency repository
    assert low_shares(study, 1, unscored="above")[("npm", "root score below 7")] == [
        0.5
    ]
    assert low_shares(study, 1, unscored="below")[("npm", "root score below 7")] == [
        1.0
    ]
    assert low_shares(study, 1, low=3.0)[("npm", "root score 7 or more")] == [0.0]


def test_aggregate_uses_scorecard_weights_and_skips_checks_that_did_not_run():
    # Code-Review weighs 7.5 and License 2.5; Packaging at -1 did not run
    assert aggregate({"Code-Review": 10, "License": 0, "Packaging": -1}) == 7.5
    assert aggregate({"Webhooks": -1}) is None


def test_aggregate_refuses_a_numeric_check_without_a_known_weight():
    assert aggregate({"Code-Review": 10, "Made-Up-Check": 3}) is None


def test_aggregate_can_return_the_unrounded_mean():
    # (7.5 * 5 + 2.5 * 4) / 10 = 4.75, published as 4.8
    checks = {"Code-Review": 5, "License": 4}
    assert aggregate(checks) == 4.8
    assert aggregate(checks, rounded=False) == 4.75


def test_one_check_simulation_counts_lifted_and_eligible_repositories(study: Study):
    study.repos["github.com/a/low"].checks_json = {"Code-Review": 4, "Maintained": 4}
    sim = one_check_fix(study, "npm")
    assert (sim.weak, sim.reproduced, sim.lifted_any, sim.lifted_any_unrounded) == (
        1,
        1,
        1,
        1,
    )
    assert sim.lifted == {"Code-Review": 1, "Maintained": 1}
    assert sim.eligible == {"Code-Review": 1, "Maintained": 1}
    assert sim.branch_protection_inconclusive == 1


def test_one_check_simulation_skips_repositories_the_weights_do_not_reproduce(
    study: Study,
):
    # the fixture's low repository scores 4 but its only check is 0
    sim = one_check_fix(study, "npm")
    assert (sim.weak, sim.reproduced, sim.lifted_any) == (1, 0, 0)


def test_a_published_aggregate_of_minus_one_is_not_a_score(study: Study):
    study.repos["github.com/a/low"].score = -1.0
    assert study.score("github.com/a/low") is None


def test_own_score_relation_bands_roots_by_their_own_score(study: Study):
    roots, _, bands = own_score_relation(study, minimum=1)["npm"]
    assert roots == 2
    assert bands == {6: (1, 1.0), 7: (1, 1.0)}


def test_indirect_only_share_counts_a_repository_reached_directly_once_as_direct(
    study: Study,
):
    # "low" is direct under "first" and indirect under "second", both in the mono root
    assert indirect_only_shares(study, minimum=1) == {"npm": [0.0, 0.0]}


def test_indirect_only_share_counts_a_repository_reached_only_indirectly(study: Study):
    study.repos["github.com/a/deep"] = type(study.repos["github.com/a/low"])(
        "github.com/a/deep", "scored", 2.0, "", "", {}
    )
    deep = type(study.nodes[0])(
        "other", "npm", "INDIRECT", "deep", "1", "github.com/a/deep", 0
    )
    study.root_dependencies["npm", "github.com/a/other"].append(deep)
    assert sorted(indirect_only_shares(study, minimum=1)["npm"]) == [0.0, 0.5]


def test_hub_sensitivity_leaves_the_most_shared_repository_out(study: Study):
    # "low" sits under both npm roots, so removing it leaves them without scored dependencies
    removed, before, after = hub_sensitivity(study, "npm", hubs=1, minimum=1)
    assert removed == ["github.com/a/low"]
    assert before == (1, 1.0)
    assert after == (0, None)


def test_advisory_association_counts_each_package_version_once(study: Study):
    # "low" (score 4) carries 1 advisory, "sibling" is in the root's own repository and is skipped
    (n_low, k_low), (n_high, k_high), ratio, interval = advisory_association(
        study, "npm"
    )
    assert (n_low, k_low) == (1, 1)
    assert (n_high, k_high) == (0, 0)
    assert ratio is None and interval is None


def test_choice_sensitivity_changes_the_group_and_the_minimum(study: Study):
    result = choice_sensitivity(study, "npm", cuts=(6.0, 8.0), minimums=(1, 5))
    # roots scoring 6 or more: "mono" (7) and "other" (6), each with a low dependency repository
    assert result[6.0, 1] == (2, 1.0)
    assert result[8.0, 1] == (0, None)
    assert result[6.0, 5] == (0, None)
