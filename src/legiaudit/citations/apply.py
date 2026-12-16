"""Write extracted references back into the normalised acts and the manifests."""

from __future__ import annotations

import json
from collections import Counter

from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.lean_gen import write_lean_shard
from legiaudit.model.types import Act, CorpusManifestRow
from legiaudit.normalize.identity import file_stem
from legiaudit.paths import data_dir, repo_root
from legiaudit.storage.compress import compress_json, decompress_json, dumps_canonical, sha256_bytes

_PROTOTYPE = "prototype-3acts"
_SAMPLE = "citation-sample"
_LEAN_ACT = ("Código do Trabalho", "eli/lei/7/2009/p")


def apply_stored_references() -> dict[str, int]:
    directory = data_dir() / "normalized" / "acts"
    loaded = []
    for path in sorted(directory.glob("*.json.zst")):
        loaded.append((path, Act.model_validate(decompress_json(path.read_bytes()))))
    index = CorpusIndex.from_acts([act for _path, act in loaded])
    written: dict[str, tuple[str, int]] = {}
    counts: dict[str, int] = {}
    for path, act in loaded:
        act.references = extract_references(act, index)
        compressed, raw, digest = compress_json(act.model_dump(mode="json"))
        path.write_bytes(compressed)
        written[act.canonical_id] = (digest, len(raw))
        counts[act.canonical_id] = len(act.references)
    for tag in (_PROTOTYPE, _SAMPLE):
        _update_manifest(tag, written)
        _update_report(tag, loaded)
    write_lean_shard(*_LEAN_ACT)
    return counts


def _update_manifest(tag: str, written: dict[str, tuple[str, int]]) -> None:
    path = data_dir() / "manifests" / f"{tag}.jsonl"
    rows = []
    for line in path.read_bytes().splitlines():
        if not line.strip():
            continue
        row = CorpusManifestRow.model_validate_json(line)
        if row.role == "normalized" and row.canonical_id in written:
            digest, size = written[row.canonical_id]
            row = row.model_copy(update={"sha256": digest, "bytes": size})
        rows.append(row)
    blob = b"".join(dumps_canonical(row.model_dump(mode="json")) + b"\n" for row in rows)
    path.write_bytes(blob)


def _update_report(tag: str, loaded: list[tuple]) -> None:
    path = repo_root() / "reports" / f"{tag}.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    by_id = {act.canonical_id: act for _path, act in loaded}
    manifest = (data_dir() / "manifests" / f"{tag}.jsonl").read_bytes()
    report["manifest_sha256"] = sha256_bytes(manifest)
    for summary in report["acts"]:
        act = by_id[summary["canonical_id"]]
        counts = Counter(ref.status.value if ref.status else "unset" for ref in act.references)
        summary["references"] = len(act.references)
        summary["references_by_status"] = dict(sorted(counts.items()))
        stem = file_stem(act.canonical_id)
        assert (data_dir() / "normalized" / "acts" / f"{stem}.json.zst").is_file()
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
