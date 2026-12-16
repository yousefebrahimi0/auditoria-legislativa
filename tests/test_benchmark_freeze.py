"""The frozen citation benchmark is immutable unless FREEZE.md is updated with it."""

import hashlib
import json
import re

from legiaudit.paths import data_dir, repo_root
from legiaudit.storage.compress import decompress_json

BENCHMARK = repo_root() / "benchmark"
FREEZE = BENCHMARK / "FREEZE.md"
TRACKED = ("citations.jsonl", "schema.json", "README.md")


def _sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


CORRECTED_PROVENANCE = (
    "AI-annotated (Grok 4.7), blind re-checked (Grok 4.6), corrected, frozen by owner 2026-12-16"
)
FROZEN_PROVENANCE = "AI-annotated (Grok 4.7), blind re-checked (Grok 4.6), frozen by owner 2026-12-16"


def test_benchmark_hashes_match_freeze_file():
    text = FREEZE.read_text(encoding="utf-8")
    assert "Status: FROZEN" in text
    assert "16 December 2026" in text
    assert "Yousef Ebrahimi" in text
    assert "200" in text
    citations_digest = _sha256(BENCHMARK / "citations.jsonl")
    assert citations_digest in text, "citations.jsonl hash is not the frozen hash"
    for name in TRACKED:
        digest = _sha256(BENCHMARK / name)
        assert digest in text, f"{name} changed without a FREEZE.md update"


def test_benchmark_cases_match_the_committed_text():
    rows = [
        json.loads(line)
        for line in (BENCHMARK / "citations.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(rows) == 200
    n_corrected = sum(1 for row in rows if row["provenance"] == CORRECTED_PROVENANCE)
    assert n_corrected == 36
    ids = [row["id"] for row in rows]
    assert ids == [f"b-{index:03d}" for index in range(1, len(rows) + 1)]
    acts = {
        act["canonical_id"]: act
        for path in (data_dir() / "normalized" / "acts").glob("*.json.zst")
        for act in [decompress_json(path.read_bytes())]
    }
    for row in rows:
        assert row["provenance"] in {CORRECTED_PROVENANCE, FROZEN_PROVENANCE}
        assert row["sample_seed"] == "auditoria-legislativa-citations-v4"
        assert re.fullmatch(r"[0-9a-f]{64}", row["sample_key"])
        act = acts[row["act_id"]]
        article = next(item for item in act["articles"] if item["eId"] == row["source_eid"])
        if row["source_number"] is None:
            text = article["text"]
            assert row["source_number_eid"] is None
        else:
            number = next(item for item in article["numbers"] if item["number"] == row["source_number"])
            text = number["text"]
            assert row["source_number_eid"] == number["eId"]
        assert text[row["span_start"] : row["span_end"]] == row["span"]
        assert hashlib.sha256(text.encode()).hexdigest() == row["unit_sha256"]
        if row["is_citation"]:
            assert row["status"]
            assert row["structure"]["target_act"]
        else:
            assert row["status"] is None
            assert row["structure"] is None
            assert row["hard_case_tag"] == "non_provision"
