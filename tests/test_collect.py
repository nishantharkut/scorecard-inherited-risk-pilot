from collections import Counter
from pathlib import Path

import pytest

from bear_pilot import cli, io
from bear_pilot.collect import collect
from bear_pilot.depsdev import repository
from bear_pilot.io import NodeRow, RepoRow, SampleRow, read_rows
from bear_pilot.scorecard import BASE

OUTPUTS = ("nodes.csv", "repos.csv", "failed_trees.csv")


@pytest.fixture
def sample_path(tmp_path):
    path = tmp_path / "sample.csv"
    path.write_text(
        "ecosystem,name,version,rank_downloads,rank_dependents\n"
        "go,root,v1,,1\n"
        "go,missing,v1,,2\n",
        encoding="utf-8",
    )
    return path


def stage(url):
    if url.endswith(":requirements"):
        return "trees"
    if url.startswith("https://api.deps.dev/"):
        return "links"
    if url.startswith((BASE, "https://api.github.com/")):
        return "scores"
    assert url.endswith("/querybatch")
    return "osv"


def reply(url, body):
    match stage(url):
        case "trees":
            if "/missing/" in url:
                return 404, None
            return 200, {
                "go": {
                    "directDependencies": [
                        {"name": "dep", "requirement": "v2"},
                        {"name": "unlinked", "requirement": "v3"},
                    ]
                }
            }
        case "links":
            name = url.split("/")[-3]
            if name == "unlinked":
                return 200, {}
            return 200, {
                "relatedProjects": [{"projectKey": {"id": f"github.com/a/{name}"}}]
            }
        case "scores":
            return 200, {"score": 7}
        case "osv":
            return 200, {"results": [{"vulns": [{}]} for _ in body["queries"]]}


@pytest.mark.parametrize("interrupted_stage", ["links", "scores", "osv"])
def test_resume_after_interruption(
    sample_path, tmp_path, monkeypatch, interrupted_stage
):
    def interrupted(url, body=None):
        if stage(url) == interrupted_stage:
            raise RuntimeError("interrupted")
        return reply(url, body)

    folder = tmp_path / "resumed"
    with pytest.raises(RuntimeError, match="interrupted"):
        collect(sample_path, folder, interrupted, workers=1)

    calls = Counter()

    def resumed(url, body=None):
        calls[stage(url)] += 1
        return reply(url, body)

    def collect_with_fake(*args, **kwargs):
        collect(*args, fetch=resumed, **kwargs)

    monkeypatch.setattr(cli, "collect", collect_with_fake)
    cli.main(["collect", str(sample_path), str(folder), "--resume", "--workers", "1"])
    assert calls["trees"] == 0
    assert calls["links"] == (3 if interrupted_stage == "links" else 0)
    assert calls["scores"] == (0 if interrupted_stage == "osv" else 2)
    assert calls["osv"] == 1

    uninterrupted = tmp_path / "uninterrupted"
    collect(sample_path, uninterrupted, lambda url, body=None: reply(url, body))
    for name in OUTPUTS:
        assert (folder / name).read_bytes() == (uninterrupted / name).read_bytes()


def test_resume_uses_sample_bytes_to_select_checkpoint(sample_path, tmp_path):
    calls = Counter()

    def fetch(url, body=None):
        calls[stage(url)] += 1
        return reply(url, body)

    folder = tmp_path / "run"
    collect(sample_path, folder, fetch, workers=1)
    sample_path.write_bytes(sample_path.read_bytes().replace(b"\n", b"\r\n"))
    calls.clear()
    collect(sample_path, folder, fetch, workers=1, resume=True)
    assert calls == {"trees": 2, "links": 3, "scores": 2, "osv": 1}


def test_resume_retries_lookup_failures(sample_path, tmp_path, capsys):
    def broken(url, body=None, **kwargs):
        if "/packages/dep/" in url and stage(url) == "links":
            return 429, None
        if url.startswith(BASE):
            return 404, None
        if url.startswith("https://api.github.com/"):
            return 403, None
        return reply(url, body)

    collect(sample_path, tmp_path, broken)
    assert "1 package lookups failed, rerun with --resume" in capsys.readouterr().out
    nodes = {row.name: row for row in read_rows(tmp_path / "nodes.csv", NodeRow)}
    assert nodes["dep"].repo == nodes["unlinked"].repo == ""
    assert read_rows(tmp_path / "repos.csv", RepoRow) == [
        RepoRow("github.com/a/root", "error", None, "", "", {})
    ]

    def recovered(url, body=None):
        assert stage(url) != "trees"
        if stage(url) == "links":
            assert "/packages/dep/" in url
        return reply(url, body)

    collect(sample_path, tmp_path, recovered, resume=True)
    assert "package lookups failed" not in capsys.readouterr().out
    assert {row.status for row in read_rows(tmp_path / "repos.csv", RepoRow)} == {
        "scored"
    }
    nodes = {row.name: row for row in read_rows(tmp_path / "nodes.csv", NodeRow)}
    assert nodes["dep"].repo == "github.com/a/dep"


@pytest.mark.parametrize("status,data", [(429, {}), (503, None), (200, None)])
def test_repository_failure_is_distinct_from_missing_link(status, data):
    assert repository(lambda url: (status, data), "npm", "a", "1") is None
    assert repository(lambda url: (200, {}), "npm", "a", "1") == ""


@pytest.mark.parametrize("existing", [False, True])
def test_short_osv_batch_writes_only_partial(sample_path, tmp_path, existing):
    folder = tmp_path / "run"
    folder.mkdir()
    for name in OUTPUTS:
        if existing:
            (folder / name).write_bytes(b"previous output")

    def short_batch(url, body=None):
        if stage(url) == "osv":
            return 200, {"results": [{}]}
        return reply(url, body)

    with pytest.raises(SystemExit, match=r"nodes\.csv\.partial") as error:
        collect(sample_path, folder, short_batch)
    assert error.value.code
    partial = read_rows(folder / "nodes.csv.partial", NodeRow)
    assert len(partial) == 3
    assert all(row.osv_advisories is None for row in partial)
    for name in OUTPUTS:
        if existing:
            assert (folder / name).read_bytes() == b"previous output"
        else:
            assert not (folder / name).exists()


def test_atomic_csv_preserves_old_file_when_replace_fails(tmp_path, monkeypatch):
    path = tmp_path / "nodes.csv"
    path.write_bytes(b"old content")

    def interrupted(source, target):
        assert source.parent == target.parent == tmp_path
        assert source != target == path
        assert read_rows(source, NodeRow) == [
            NodeRow("root", "go", "SELF", "root", "v1")
        ]
        assert target.read_bytes() == b"old content"
        raise OSError("interrupted")

    monkeypatch.setattr(io.os, "replace", interrupted)
    with pytest.raises(OSError, match="interrupted"):
        io.write_rows(path, NodeRow, [NodeRow("root", "go", "SELF", "root", "v1")])
    assert path.read_bytes() == b"old content"
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(
    "args",
    [
        ["sample", "out.csv", "0"],
        ["sample", "out.csv", "-1"],
        ["sample", "out.csv", "--workers", "0"],
        ["collect", "sample.csv", "out", "--workers", "-1"],
    ],
)
def test_cli_rejects_nonpositive_arguments(args, capsys):
    with pytest.raises(SystemExit) as error:
        cli.main(args)
    assert error.value.code == 2
    assert "expected a positive integer" in capsys.readouterr().err


def test_collect_cli_creates_missing_output_directory(tmp_path: Path):
    sample = tmp_path / "empty.csv"
    io.write_rows(sample, SampleRow, [])
    folder = tmp_path / "missing" / "output"
    cli.main(["collect", str(sample), str(folder)])
    assert all((folder / name).is_file() for name in OUTPUTS)
