"""Checks that run against the committed prototype corpus."""

import json
from collections import Counter

from legiaudit.cli import validate_repo
from legiaudit.collect.prototype import CORPUS_TAG
from legiaudit.paths import data_dir, repo_root
from legiaudit.storage.compress import decompress_bytes, decompress_json, sha256_bytes


def test_validate_repo():
    errors = validate_repo()
    assert errors == []


def test_three_acts_have_bodies_and_the_report_matches():
    report = json.loads((repo_root() / "reports" / f"{CORPUS_TAG}.json").read_text(encoding="utf-8"))
    assert len(report["acts"]) == 3
    manifest = (data_dir() / "manifests" / f"{CORPUS_TAG}.jsonl").read_bytes()
    assert sha256_bytes(manifest) == report["manifest_sha256"]
    by_name = {item["name"]: item for item in report["acts"]}
    for name in ("Código do Trabalho", "Código Penal", "Código Civil"):
        summary = by_name[name]
        act = decompress_json(_path_for(summary["canonical_id"]).read_bytes())
        assert len(act["divisions"]) == summary["divisions"]
        assert len(act["articles"]) == summary["articles"]
        assert act["articles"], name
        assert act["references"]
        assert len(act["references"]) == summary["references"]
        counted = Counter(
            (ref["status"] or "unset") for ref in act["references"]
        )
        assert counted == Counter(summary["references_by_status"])
        assert act["version_token"]
        bodies = {body["id"]: body for body in act["numbering_bodies"]}
        assert "dec" in bodies
        others = [body_id for body_id in bodies if body_id != "dec"]
        assert others, name
        decree = [
            article
            for article in act["articles"]
            if article["body_id"] == "dec" and article["number"] == "1" and not article["suffix"]
        ]
        annex = [
            article
            for article in act["articles"]
            if article["body_id"] == others[0] and article["number"] == "1" and not article["suffix"]
        ]
        assert decree and annex, name
        assert decree[0]["eId"] != annex[0]["eId"]
        assert summary["references"] > 0
    relations = _relations()
    counts = Counter(row["target_canonical_id"] for row in relations)
    for summary in report["acts"]:
        assert counts[summary["canonical_id"]] == summary["relations"]
        assert summary["relations"] > 0


def test_republicacao_scan_and_rectifications():
    """Compare republicação structure when DRE recorded one. Always check rectificações."""
    report = json.loads((repo_root() / "reports" / f"{CORPUS_TAG}.json").read_text(encoding="utf-8"))
    relations = _relations()
    republished = [row for row in relations if row["type"] == "republishes"]
    rectified = [row for row in relations if row["type"] == "rectifies"]
    assert rectified, "expected at least one retificação in the prototype timelines"
    for row in republished:
        act = decompress_json(_path_for(row["target_canonical_id"]).read_bytes())
        labels = [division["label"].lower() for division in act["divisions"]]
        assert any("republic" in label for label in labels) or row["affected_path"]
    # The scan itself ran across every prototype act.
    assert {item["name"] for item in report["acts"]} == {
        "Código do Trabalho",
        "Código Penal",
        "Código Civil",
    }


def test_civil_code_uses_the_consolidation_eli():
    """DRE's consolidated record carries an ELI. The 1966 publication ELI still 404s."""
    report = json.loads((repo_root() / "reports" / f"{CORPUS_TAG}.json").read_text(encoding="utf-8"))
    civil = next(item for item in report["acts"] if item["name"] == "Código Civil")
    assert civil["canonical_id"] == "eli/dec-lei/47344/1966/p"
    act = decompress_json(_path_for(civil["canonical_id"]).read_bytes())
    assert "/cons/" in (act["eli_url"] or "")
    work = next(item for item in report["acts"] if item["name"] == "Código do Trabalho")
    assert work["canonical_id"] == "eli/lei/7/2009/p"


def test_lean_lock_matches_manifest_and_shard():
    lock = json.loads((repo_root() / "lean" / "corpus.lock.json").read_text(encoding="utf-8"))
    manifest = (data_dir() / "manifests" / f"{CORPUS_TAG}.jsonl").read_bytes()
    assert lock["manifest_sha256"] == sha256_bytes(manifest)
    text = (repo_root() / "lean" / "AuditoriaLegislativa" / "CorpusHash.lean").read_text(encoding="utf-8")
    assert lock["manifest_sha256"] in text
    meta = json.loads((repo_root() / "lean" / "shard_meta.json").read_text(encoding="utf-8"))
    act = decompress_json(_path_for(meta["canonical_id"]).read_bytes())
    eids = [article["eId"] for article in act["articles"]]
    assert len(eids) == meta["article_count"] == len(set(eids))
    assert sha256_bytes("\n".join(eids).encode("utf-8")) == meta["eids_sha256"]
    shard = (repo_root() / "lean" / "AuditoriaLegislativa" / "Acts" / "Prototype.lean").read_text(
        encoding="utf-8"
    )
    assert f"def articleCount : Nat := {len(eids)}" in shard
    for banned in ("sorry", "axiom", "native_decide", "admit"):
        assert banned not in shard


def _path_for(canonical_id: str):
    from legiaudit.normalize.identity import file_stem

    return data_dir() / "normalized" / "acts" / f"{file_stem(canonical_id)}.json.zst"


def _relations():
    raw = decompress_bytes((data_dir() / "relations" / "relations.jsonl.zst").read_bytes())
    return [json.loads(line) for line in raw.splitlines() if line.strip()]
