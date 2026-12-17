import importlib.util
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "manifest.py"


def load():
    spec = importlib.util.spec_from_file_location("manifest", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_saved_data_matches_its_manifest(capsys):
    assert load().main("check") == 0, capsys.readouterr().out
