"""The parser is scored against the frozen benchmark and does not rewrite it."""

import importlib.util
from pathlib import Path

from legiaudit.paths import repo_root


def _score():
    path = repo_root() / "scripts" / "score_citations.py"
    spec = importlib.util.spec_from_file_location("score_citations", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.score()


def test_benchmark_score_meets_the_documented_thresholds():
    report = _score()
    assert report["passes"], report


def test_parser_package_does_not_touch_the_benchmark():
    root = repo_root() / "src" / "legiaudit" / "citations"
    for path in root.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "citations.jsonl" not in text
        assert "FREEZE.md" not in text
        assert "benchmark/" not in text


def test_score_script_lives_outside_the_parser_package():
    assert Path(repo_root() / "scripts" / "score_citations.py").is_file()
