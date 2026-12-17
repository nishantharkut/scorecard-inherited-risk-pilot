from pathlib import Path
from unittest.mock import Mock, call

import pytest

from bear_pilot.collect import collect
from bear_pilot.io import NodeRow, RepoRow, SampleRow, read_rows
from bear_pilot.osv import advisory_count, batch_counts
from bear_pilot.probe import probe
from bear_pilot.scorecard import BASE, scorecard

ROOT_TOOLS = Path(__file__).resolve().parents[1] / "tools"

SCORE = {
    "score": 0,
    "date": "2026-12-14",
    "scorecard": {"version": "v5"},
    "checks": [{"name": "Maintained", "score": 1}],
}


def test_scorecard_slash_retry():
    fetch = Mock(side_effect=[(404, None), (200, SCORE)])
    record = scorecard(fetch, "github.com/a/b")
    assert record == RepoRow(
        "github.com/a/b", "scored_via_slash", 0, "2026-12-14", "v5", {"Maintained": 1}
    )
    assert fetch.call_args_list == [
        call(BASE + "github.com/a/b"),
        call(BASE + "github.com/a/b/"),
    ]


def test_scorecard_canonical_retry_also_tries_slash(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    fetch = Mock(
        side_effect=[
            (404, None),
            (404, None),
            (200, {"full_name": "A/B"}),
            (404, None),
            (200, SCORE),
        ]
    )
    assert scorecard(fetch, "github.com/a/b").status == "scored_via_canonical_name"
    assert fetch.call_args_list == [
        call(BASE + "github.com/a/b"),
        call(BASE + "github.com/a/b/"),
        call(
            "https://api.github.com/repos/a/b",
            headers={"Accept": "application/vnd.github+json"},
        ),
        call(BASE + "github.com/A/B"),
        call(BASE + "github.com/A/B/"),
    ]


@pytest.mark.parametrize(
    ("repo", "replies", "status"),
    [
        ("github.com/a/b", [(200, SCORE)], "scored"),
        (
            "github.com/a/b",
            [(404, None), (404, None), (200, {"full_name": "a/b"})],
            "no_result",
        ),
        ("github.com/a/b", [(404, None), (404, None), (404, None)], "no_repo"),
        ("github.com/a/b", [(503, None)], "error"),
        ("", [], "no_repo"),
    ],
)
def test_scorecard_terminal_statuses(repo, replies, status):
    assert scorecard(Mock(side_effect=replies), repo).status == status


def test_go_version_prefix_removed_only_for_go():
    osv = "https://api.osv.dev/v1/"
    fetch = Mock(
        side_effect=[(200, {"vulns": [{}]}), (200, {"results": [{}, {"vulns": [{}]}]})]
    )
    go = {"package": {"name": "example.com/mod", "ecosystem": "Go"}, "version": "1.2.3"}
    npm = {"package": {"name": "pkg", "ecosystem": "npm"}, "version": "v1.2.3"}
    assert advisory_count(fetch, "go", "example.com/mod", "v1.2.3") == 1
    assert batch_counts(
        fetch, [("go", "example.com/mod", "v1.2.3"), ("npm", "pkg", "v1.2.3")]
    ) == (200, [0, 1])
    assert fetch.call_args_list == [
        call(osv + "query", go),
        call(osv + "querybatch", {"queries": [go, npm]}),
    ]


def test_collect_and_probe_write_legacy_csvs(tmp_path: Path):
    def fetch(url, body=None):
        if url.endswith("missing/versions/v1:requirements"):
            return 404, None
        if url.endswith(":requirements"):
            return 200, {
                "go": {"directDependencies": [{"name": "dep", "requirement": "v2"}]}
            }
        if url.startswith("https://api.deps.dev/"):
            return 200, {"relatedProjects": [{"projectKey": {"id": "github.com/a/b"}}]}
        if url.startswith(BASE):
            return 200, SCORE
        if url.endswith("/querybatch"):
            return 200, {"results": [{} for _ in body["queries"]]}
        assert url.endswith("/query")
        return 200, {"vulns": [{}]}

    sample = tmp_path / "sample.csv"
    sample.write_text(
        "ecosystem,name,version,rank_downloads,rank_dependents\ngo,root,v1,,1\ngo,missing,v1,,2\n",
        encoding="utf-8",
    )
    collect(sample, tmp_path, fetch, workers=2)
    assert read_rows(tmp_path / "nodes.csv", NodeRow) == [
        NodeRow("root", "go", "SELF", "root", "v1", "github.com/a/b", 0),
        NodeRow("root", "go", "DIRECT", "dep", "v2", "github.com/a/b", 0),
    ]
    assert len(read_rows(tmp_path / "repos.csv", RepoRow)) == 1
    assert read_rows(tmp_path / "failed_trees.csv", SampleRow) == [
        SampleRow("go", "missing", "v1", None, 2)
    ]

    probe("go", "root", "v1", tmp_path, fetch)
    assert (tmp_path / "root-v1.csv").read_text(encoding="utf-8").splitlines() == [
        "package,version,relation,repo,scorecard_status,score,scorecard_date,scorecard_version,osv_advisories",
        "root,v1,SELF,github.com/a/b,scored,0,2026-12-14,v5,1",
        "dep,v2,DIRECT,github.com/a/b,scored,0,2026-12-14,v5,1",
    ]


def test_sampler_merges_rankings_and_uses_dependents_only_for_go(tmp_path: Path):
    from bear_pilot.ecosystems import sample

    pages = {
        ("npmjs.org", "downloads", 1): [
            {"name": "skip"},
            {"name": "both", "latest_release_number": "1"},
        ],
        ("npmjs.org", "dependent_repos_count", 1): [
            {"name": "both", "latest_release_number": "2"},
            {"name": "dep", "latest_release_number": "3"},
        ],
        ("proxy.golang.org", "dependent_repos_count", 1): [
            {"name": "example.com/go", "latest_release_number": "v1"}
        ],
    }
    urls = []

    def fetch(url, **kwargs):
        urls.append(url)
        registry = url.split("/registries/")[1].split("/")[0]
        sort = url.split("sort=")[1].split("&")[0]
        page = int(url.split("&page=")[1])
        return 200, pages.get((registry, sort, page), [])

    path = tmp_path / "sample.csv"
    sample(path, 2, ["npm", "go"], fetch, workers=2)
    assert read_rows(path, SampleRow) == [
        SampleRow("npm", "both", "1", 2, 1),
        SampleRow("npm", "dep", "3", None, 2),
        SampleRow("go", "example.com/go", "v1", None, 1),
    ]
    assert len(urls) == 3
    assert not any(
        "registries/proxy.golang.org/packages?sort=downloads" in u for u in urls
    )


def test_sampler_fetches_the_final_partial_page(tmp_path: Path):
    from bear_pilot.ecosystems import sample

    def package(rank):
        return {"name": f"p{rank}", "latest_release_number": "1"}

    pages = {
        1: [package(rank) for rank in range(1, 101)],
        2: [package(rank) for rank in range(101, 151)],
    }
    requested = []

    def fetch(url, **kwargs):
        page = int(url.split("&page=")[1])
        requested.append(page)
        return 200, pages.get(page, [])

    path = tmp_path / "sample.csv"
    sample(path, 120, ["go"], fetch)
    assert sorted(requested) == [1, 2]
    rows = read_rows(path, SampleRow)
    assert [row.rank_dependents for row in rows] == list(range(1, 121))

    requested.clear()
    sample(path, 30, ["go"], fetch)
    assert requested == [1]
    assert len(read_rows(path, SampleRow)) == 30


def test_repository_skips_sponsors_links_and_prefers_source_repo():
    from bear_pilot.depsdev import repository

    reply = {
        "relatedProjects": [
            {
                "projectKey": {"id": "github.com/sponsors/someone"},
                "relationType": "UNKNOWN",
            },
            {
                "projectKey": {"id": "github.com/other/docs"},
                "relationType": "ISSUE_TRACKER",
            },
            {
                "projectKey": {"id": "github.com/owner/project"},
                "relationType": "SOURCE_REPO",
            },
        ]
    }
    assert (
        repository(lambda url: (200, reply), "pypi", "x", "1")
        == "github.com/owner/project"
    )
    only_sponsors = {
        "relatedProjects": [{"projectKey": {"id": "github.com/sponsors/someone"}}]
    }
    assert repository(lambda url: (200, only_sponsors), "pypi", "x", "1") == ""


def test_lock_fallback_name_normalisation_and_snapshot_trees(
    tmp_path, monkeypatch: pytest.MonkeyPatch
):
    import importlib.util

    monkeypatch.syspath_prepend(str(ROOT_TOOLS))
    spec = importlib.util.spec_from_file_location(
        "lock_fallback", ROOT_TOOLS / "lock_fallback.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.norm("pypi", "Foo_Bar.baz") == "foo-bar-baz"
    assert module.norm("npm", "@Scope/Pkg") == "@scope/pkg"
    (tmp_path / "nodes.csv").write_text(
        "root,ecosystem,relation,name,version,repo,osv_advisories\n"
        "boto3,pypi,SELF,boto3,1.0,github.com/a/b,0\n"
        "boto3,pypi,DIRECT,Bot_Core,2.0,github.com/a/c,0\n"
    )
    trees, versions = module.snapshot_trees(tmp_path)
    assert trees == {("pypi", "boto3"): {"bot-core"}}
    assert versions == {("pypi", "boto3"): "1.0"}


def test_workers_options_reach_collect_and_sample(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from bear_pilot import cli

    calls = []
    monkeypatch.setattr(cli, "collect", lambda *args, **kwargs: calls.append(kwargs))
    monkeypatch.setattr(cli, "sample", lambda *args, **kwargs: calls.append(kwargs))
    cli.main(["collect", "s.csv", str(tmp_path)])
    cli.main(["collect", "s.csv", str(tmp_path), "--workers", "3"])
    cli.main(["sample", "out.csv", "--workers", "5"])
    assert calls == [{"workers": 12}, {"workers": 3}, {"workers": 5}]
