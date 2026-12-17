from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from ..io import NodeRow, RepoRow, SampleRow, read_rows

LOW = 5.0
ROOT_SPLIT = 7.0
ROOT_GROUPS = (
    f"root score {ROOT_SPLIT:g} or more",
    f"root score below {ROOT_SPLIT:g}",
)
RootKey = tuple[str, str]


@dataclass
class Study:
    sample: list[SampleRow]
    nodes: list[NodeRow]
    repos: dict[str, RepoRow]
    trees: dict[RootKey, list[NodeRow]]
    own: dict[RootKey, str]
    root_dependencies: dict[RootKey, list[NodeRow]]

    @classmethod
    def load(cls, folder: Path) -> "Study":
        sample = read_rows(folder / "sample.csv", SampleRow)
        nodes = read_rows(folder / "nodes.csv", NodeRow)
        repos = {row.repo: row for row in read_rows(folder / "repos.csv", RepoRow)}
        trees: dict[RootKey, list[NodeRow]] = defaultdict(list)
        for node in nodes:
            trees[node.root_key].append(node)
        own = {
            key: next((node.repo for node in tree if node.relation == "SELF"), "")
            for key, tree in trees.items()
        }
        root_dependencies: dict[RootKey, list[NodeRow]] = defaultdict(list)
        study = cls(sample, nodes, repos, trees, own, root_dependencies)
        for ecosystem, name in sorted(trees):
            key = ecosystem, name
            root = ecosystem, own[key] or "pkg:" + name
            root_dependencies[root].extend(
                node for node in trees[key] if study.is_inherited(node)
            )
        return study

    def is_inherited(self, node: NodeRow) -> bool:
        return node.relation != "SELF" and (
            not node.repo or node.repo != self.own[node.root_key]
        )

    def score(self, repo: str) -> float | None:
        record = self.repos.get(repo)
        if not record or not record.status.startswith("scored") or record.score is None:
            return None
        # Scorecard publishes -1 when no check could be scored
        return record.score if 0 <= record.score <= 10 else None

    def root_group(self, repo: str) -> str | None:
        score = self.score(repo)
        if score is None:
            return None
        return ROOT_GROUPS[0] if score >= ROOT_SPLIT else ROOT_GROUPS[1]
