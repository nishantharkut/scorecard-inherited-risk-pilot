"""Write or check data/schema.json, the column definitions of the study CSVs.

The columns and types come from the row classes in src/bear_pilot/io.py, so the schema cannot
drift from the code. Descriptions and allowed values are kept here.

Usage:
  python tools/data_schema.py write
  python tools/data_schema.py check
"""

import json
import sys
import types
from dataclasses import fields
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bear_pilot.io import NodeRow, RepoRow, SampleRow

SCHEMA = Path(__file__).resolve().parents[1] / "data" / "schema.json"

DESCRIPTIONS = {
    "ecosystem": "Package registry: npm, pypi, cargo, maven or go.",
    "name": "Package name as the registry spells it.",
    "version": "Version selected at sampling (sample.csv) or resolved for the node (nodes.csv).",
    "rank_downloads": "One-based download rank from ecosyste.ms, empty when absent from that list.",
    "rank_dependents": "One-based dependent-repository rank from ecosyste.ms, empty when absent from that list.",
    "root": "Sampled package whose dependency tree contains the node.",
    "relation": "SELF for the root, DIRECT or INDIRECT for a dependency.",
    "repo": "GitHub repository (github.com/owner/repo) linked by deps.dev, empty when there is none.",
    "osv_advisories": "Number of OSV advisories for the exact version, empty when the lookup failed.",
    "status": "Scorecard lookup outcome, see allowed values.",
    "score": "Aggregate Scorecard score from 0 to 10, empty when unavailable.",
    "scorecard_date": "Scan date or timestamp reported by the API, empty when unavailable.",
    "scorecard_version": "Scorecard version that produced the result.",
    "checks_json": "JSON object of check name to check score (-1 means the check did not apply).",
}
ALLOWED = {
    "ecosystem": ["npm", "pypi", "cargo", "maven", "go"],
    "relation": ["SELF", "DIRECT", "INDIRECT"],
    "status": [
        "scored",
        "scored_via_slash",
        "scored_via_canonical_name",
        "no_result",
        "no_repo",
        "error",
    ],
}
FILES = {
    "sample.csv": SampleRow,
    "failed_trees.csv": SampleRow,
    "nodes.csv": NodeRow,
    "repos.csv": RepoRow,
}
KEYS = {
    "sample.csv": ["ecosystem", "name"],
    "failed_trees.csv": ["ecosystem", "name"],
    "nodes.csv": ["root", "ecosystem", "relation", "name", "version"],
    "repos.csv": ["repo"],
}


EMPTY_WHEN_NO_RESULT = {"scorecard_date", "scorecard_version"}


def type_name(annotation: object) -> tuple[str, bool]:
    """Return a plain type name and whether the type itself allows an empty value."""
    if isinstance(annotation, types.UnionType):
        parts = [part for part in annotation.__args__ if part is not type(None)]
        return type_name(parts[0])[0], True
    names = {str: "string", int: "integer", float: "number", dict: "json object"}
    return names.get(annotation, str(annotation)), False


def build() -> dict:
    out = {}
    for name, row in FILES.items():
        columns = []
        for field in fields(row):
            kind, nullable = type_name(field.type)
            nullable = (
                nullable or field.default == "" or field.name in EMPTY_WHEN_NO_RESULT
            )
            column = {"name": field.name, "type": kind, "empty_allowed": nullable}
            column["description"] = DESCRIPTIONS[field.name]
            if field.name in ALLOWED:
                column["allowed"] = ALLOWED[field.name]
            columns.append(column)
        out[name] = {"columns": columns, "key": KEYS[name]}
    return {"files": out}


def main(command: str) -> int:
    expected = json.dumps(build(), indent=1) + "\n"
    if command == "write":
        SCHEMA.write_text(expected)
        print(f"wrote {SCHEMA}")
        return 0
    if SCHEMA.read_text() == expected:
        print("schema matches the row classes")
        return 0
    print("schema.json differs from the row classes")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "check"))
