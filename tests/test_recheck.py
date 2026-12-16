"""Blind recheck files exist and match the citation benchmark schema."""

import json

from jsonschema import Draft202012Validator

from legiaudit.paths import repo_root

BENCHMARK = repo_root() / "benchmark"
RECHECK = BENCHMARK / "recheck"
SCHEMA = json.loads((BENCHMARK / "schema.json").read_text(encoding="utf-8"))
EXPECTED_FIELDS = {
    "is_citation",
    "hard_case_tag",
    "status",
    "structure",
    "provenance",
    "unsure",
}


def _jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_blind_input_strips_expected_fields_and_keeps_location():
    path = RECHECK / "blind_input.jsonl"
    assert path.is_file()
    rows = _jsonl(path)
    assert len(rows) == 200
    assert [row["id"] for row in rows] == [f"b-{index:03d}" for index in range(1, 201)]
    for row in rows:
        assert EXPECTED_FIELDS.isdisjoint(row)
        assert row["span"]
        assert "unit_text" in row
        assert row["unit_text"][row["span_start"] : row["span_end"]] == row["span"]


def test_second_annotations_match_the_benchmark_schema():
    path = RECHECK / "second_annotations.jsonl"
    assert path.is_file()
    rows = _jsonl(path)
    assert len(rows) == 200
    validator = Draft202012Validator(SCHEMA)
    errors = [error.message for row in rows for error in validator.iter_errors(row)]
    assert errors == []
    assert [row["id"] for row in rows] == [f"b-{index:03d}" for index in range(1, 201)]
    assert all("Grok 4.6" in row["provenance"] for row in rows)
    for row in rows:
        if row["is_citation"]:
            assert row["status"]
            assert row["structure"]["target_act"]
        else:
            assert row["status"] is None
            assert row["structure"] is None


def test_recheck_report_exists():
    assert (RECHECK / "REPORT.md").is_file()
    text = (RECHECK / "REPORT.md").read_text(encoding="utf-8")
    assert "Cohen" in text
    assert "disagreement" in text.lower()


def test_corrections_applied_log_exists():
    path = RECHECK / "CORRECTIONS-APPLIED.md"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "b-035" in text
    assert "Old status" in text
    assert "New status" in text
