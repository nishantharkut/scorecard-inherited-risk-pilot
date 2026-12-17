import json
import subprocess
import sys
from pathlib import Path
from statistics import median

import pytest

from bear_pilot.analysis import (
    comparability,
    missing_data,
    relation_counts,
    sampling_sizes,
    scan_age,
)
from bear_pilot.analysis.risk import (
    NO_SCORE_GROUP,
    advisory_groups,
    advisory_roots,
    common_gaps,
    hidden_risk,
    shared_weak_points,
)
from bear_pilot.analysis.study import Study
from bear_pilot.cli import main
from bear_pilot.ecosystems import REGISTRIES

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures" / "baseline"


def analysis_numbers(study: Study) -> dict:
    """Collect the analysis results that the first run recorded, in the baseline layout."""
    present = {node.ecosystem for node in study.nodes}
    ecosystems = [eco for eco in REGISTRIES if eco in present]
    statuses, unlinked, dependencies = missing_data(study)
    ranked = shared_weak_points(study)
    advisories = advisory_groups(study)
    scores = comparability(study)
    sizes = sampling_sizes(study)
    return {
        "sampling": {
            eco: {
                cohort: {
                    "trees": len(group),
                    "median": median(group),
                    "at_most_5": sum(size <= 5 for size in group),
                }
                for (name, cohort), group in sizes.items()
                if name == eco
            }
            for eco in ecosystems
        },
        "missing_data": {
            "statuses": dict(statuses),
            "unlinked": unlinked,
            "dependencies": dependencies,
        },
        "common_gaps": {
            check: {eco: list(cell) for eco, cell in cells.items()}
            for check, cells in common_gaps(study, ecosystems)
        },
        "hidden_risk": {
            str(minimum): {
                f"{eco}/{group}": list(counts)
                for (eco, group), counts in hidden_risk(study, minimum).items()
            }
            for minimum in (1, 10)
        },
        "shared": {
            "distinct": len(ranked),
            "links": sum(len(roots) for _, roots in ranked),
            "top": [
                [len(roots), study.score(repo), repo] for repo, roots in ranked[:10]
            ],
            "top10_links": sum(len(roots) for _, roots in ranked[:10]),
            "two_or_more_roots": sum(len(roots) >= 2 for _, roots in ranked),
        },
        "advisories": {
            label: list(counts)
            for label, counts in advisories.items()
            if label != NO_SCORE_GROUP
        },
        "no_score_versions": advisories[NO_SCORE_GROUP][0],
        "advisory_roots": {
            f"{eco}/{group}": list(counts)
            for (eco, group), counts in advisory_roots(study).items()
        },
        "relations": {
            f"{eco}/{relation}": list(counts)
            for (eco, relation), counts in relation_counts(study, ecosystems).items()
        },
        "comparability": {
            **scores,
            "spearman": round(scores["spearman"], 2),
        },
        "scan_age": {
            key: scan_age(study)[key]
            for key in ("versions", "oldest", "before_cutoff", "scored")
        },
    }


@pytest.mark.parametrize(
    ("snapshot", "baseline"),
    [
        ("2026-12-14-npm-pypi", "analyze-npm-pypi.json"),
        ("2026-12-14-cargo-maven-go", "analyze-cargo-maven-go.json"),
    ],
)
def test_analysis_numbers_match_first_run(snapshot, baseline):
    expected = json.loads((FIXTURES / baseline).read_text(encoding="utf-8"))
    del expected["_source"]
    actual = analysis_numbers(Study.load(ROOT / "data" / snapshot))
    # The first run listed tied repositories in a different order, so compare as sets of rows.
    for numbers in (actual, expected):
        numbers["shared"]["top"].sort()
    assert actual == expected


def test_probe_summary_reproduces_baseline(capsys: pytest.CaptureFixture[str]):
    main(["summarize", str(ROOT / "data" / "2026-12-14-express-pilot")])
    expected = (FIXTURES / "summarize-results.txt").read_text(encoding="utf-8")
    assert [line.split() for line in capsys.readouterr().out.splitlines()] == [
        line.split() for line in expected.splitlines()
    ]


def test_guac_comparison_reproduces_saved_report():
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / "guac_compare.py"),
            str(ROOT / "data" / "2026-12-16-guac"),
            str(ROOT / "data" / "2026-12-14-npm-pypi"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    saved = (ROOT / "reports" / "guac-question-2-2026-12-16.txt").read_text()
    assert result.stdout == saved
    assert "npm 9 projects. median weak share: GUAC 52%" in saved
    assert "pypi 15 projects. median weak share: GUAC 20%" in saved


@pytest.mark.parametrize(
    ("snapshot", "report"),
    [
        ("2026-12-14-npm-pypi", "analyze-npm-pypi.txt"),
        ("2026-12-14-cargo-maven-go", "analyze-cargo-maven-go.txt"),
        ("2026-12-17-npm-pypi-top5000", "analyze-npm-pypi-top5000.txt"),
        ("2026-12-17-cargo-top5000", "analyze-cargo-top5000.txt"),
        ("2026-12-17-cargo-top5000-lock", "analyze-cargo-top5000-lock.txt"),
    ],
)
def test_saved_analysis_reports_are_current(
    snapshot, report, capsys: pytest.CaptureFixture[str]
):
    main(["analyze", str(ROOT / "data" / snapshot)])
    assert capsys.readouterr().out == (ROOT / "reports" / report).read_text(
        encoding="utf-8"
    )


def test_saved_probe_summary_is_current(capsys: pytest.CaptureFixture[str]):
    main(["summarize", str(ROOT / "data" / "2026-12-14-express-pilot")])
    assert capsys.readouterr().out == (
        ROOT / "reports" / "summarize-express-pilot.txt"
    ).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("tool", "arguments", "report"),
    [
        (
            "guac_compare.py",
            ("2026-12-17-guac", "2026-12-17-npm-pypi-top5000"),
            "guac-question-2-2026-12-17.txt",
        ),
        ("sbom_lock_check.py", ("2026-12-17-guac",), "sbom-lock-check-2026-12-17.txt"),
        (
            "tree_compare.py",
            ("2026-12-17-guac", "2026-12-17-npm-pypi-top5000"),
            "tree-compare-2026-12-17.txt",
        ),
    ],
)
def test_wide_guac_run_reports_reproduce(tool, arguments, report):
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "tools" / tool),
            *(str(ROOT / "data" / a) for a in arguments),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout == (ROOT / "reports" / report).read_text(encoding="utf-8")
