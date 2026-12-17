import csv
import json
import os
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, fields
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TextIO, TypeVar


@dataclass
class SampleRow:
    ecosystem: str
    name: str
    version: str
    rank_downloads: int | None = None
    rank_dependents: int | None = None


@dataclass
class NodeRow:
    root: str
    ecosystem: str
    relation: str
    name: str
    version: str
    repo: str = ""
    osv_advisories: int | None = None

    @property
    def package_key(self) -> tuple[str, str, str]:
        return self.ecosystem, self.name, self.version

    @property
    def root_key(self) -> tuple[str, str]:
        return self.ecosystem, self.root


@dataclass
class RepoRow:
    repo: str
    status: str
    score: float | None
    scorecard_date: str
    scorecard_version: str
    checks_json: dict[str, int]


@dataclass
class ProbeRow:
    package: str
    version: str
    relation: str
    repo: str
    scorecard_status: str
    score: float | None
    scorecard_date: str
    scorecard_version: str
    osv_advisories: int | None


Row = TypeVar("Row", SampleRow, NodeRow, RepoRow, ProbeRow)


def read_rows(path: Path, row_type: type[Row]) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as stream:
        return parse_rows(stream, row_type)


def parse_rows(stream: TextIO, row_type: type[Row]) -> list[Row]:
    converters: dict[str, Callable[[str], object]] = {
        "rank_downloads": int,
        "rank_dependents": int,
        "osv_advisories": int,
        "score": float,
        "checks_json": json.loads,
    }
    rows = []
    for record in csv.DictReader(stream):
        for field, convert in converters.items():
            if field in record:
                record[field] = convert(record[field]) if record[field] else None
        rows.append(row_type(**record))
    return rows


@contextmanager
def atomic_text(path: Path) -> Iterator[TextIO]:
    """Replace the destination only after the temporary file has been written."""
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            yield stream
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_rows(path: Path, row_type: type[Row], rows: Iterable[Row]) -> None:
    columns = [field.name for field in fields(row_type)]
    with atomic_text(path) as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            record = vars(row).copy()
            if "checks_json" in record:
                record["checks_json"] = json.dumps(record["checks_json"])
            writer.writerow(record)
