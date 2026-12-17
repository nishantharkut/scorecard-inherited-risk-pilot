from bear_pilot.analysis.package_repos import release_repositories
from bear_pilot.io import NodeRow


def test_release_repository_links_do_not_leak_between_versions():
    def node(name, version, repo):
        return NodeRow("root", "pypi", "DIRECT", name, version, repo)

    observed = [
        node("example_pkg", "1.0", "github.com/first/source"),
        node("Example.Pkg", "1.0", "github.com/first/source"),
        node("example-pkg", "2.0", "github.com/second/source"),
        node("example-pkg", "3.0", "github.com/first/source"),
        node("example-pkg", "3.0", "github.com/second/source"),
        node("example-pkg", "4.0", ""),
    ]
    expected = {
        ("pypi", "example-pkg", "1.0"): "github.com/first/source",
        ("pypi", "example-pkg", "2.0"): "github.com/second/source",
    }
    assert release_repositories(observed) == expected
    assert release_repositories(reversed(observed)) == expected
