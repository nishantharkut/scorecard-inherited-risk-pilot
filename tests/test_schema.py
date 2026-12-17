import csv
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load():
    spec = importlib.util.spec_from_file_location(
        "data_schema", ROOT / "tools" / "data_schema.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_saved_schema_matches_the_row_classes():
    assert load().main("check") == 0


def test_every_study_csv_matches_the_schema():
    schema = json.loads((ROOT / "data" / "schema.json").read_text())["files"]
    problems = []
    for folder in sorted((ROOT / "data").glob("2026-12-1*")):
        for name, spec in schema.items():
            path = folder / name
            if not path.exists():
                continue
            with path.open(newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                if reader.fieldnames != [column["name"] for column in spec["columns"]]:
                    problems.append(f"{path}: header differs")
                    continue
                required = [
                    c["name"] for c in spec["columns"] if not c["empty_allowed"]
                ]
                allowed = {
                    c["name"]: set(c["allowed"])
                    for c in spec["columns"]
                    if "allowed" in c
                }
                for number, row in enumerate(reader, start=2):
                    empty = [column for column in required if not row[column]]
                    outside = [
                        c
                        for c, values in allowed.items()
                        if row[c] and row[c] not in values
                    ]
                    if empty or outside:
                        problems.append(
                            f"{path}:{number}: empty {empty} outside {outside}"
                        )
                        break
    assert not problems, problems[:5]
