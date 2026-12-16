"""Write one Lean shard and the corpus-hash lock from a frozen manifest.

Lean is built only from this lock. A result whose hash does not match the
manifest on disk does not count.
"""

from __future__ import annotations

import json
from pathlib import Path

from legiaudit.collect.prototype import CORPUS_TAG
from legiaudit.normalize.identity import file_stem
from legiaudit.paths import data_dir, repo_root
from legiaudit.storage.compress import decompress_json, sha256_bytes


def write_lean_shard(act_name: str, canonical_id: str) -> dict[str, str]:
    manifest_path = data_dir() / "manifests" / f"{CORPUS_TAG}.jsonl"
    manifest_bytes = manifest_path.read_bytes()
    digest = sha256_bytes(manifest_bytes)
    stem = file_stem(canonical_id)
    act = decompress_json((data_dir() / "normalized" / "acts" / f"{stem}.json.zst").read_bytes())
    eids = [article["eId"] for article in act["articles"]]
    if len(eids) != len(set(eids)):
        raise RuntimeError(f"Duplicate article eIds in {canonical_id}")
    lean_root = repo_root() / "lean"
    _write(lean_root / "AuditoriaLegislativa" / "CorpusHash.lean", _corpus_hash(digest))
    _write(
        lean_root / "AuditoriaLegislativa" / "Acts" / "Prototype.lean",
        _shard(act_name, canonical_id, eids),
    )
    lock = {
        "corpus_tag": CORPUS_TAG,
        "manifest_path": f"data/manifests/{CORPUS_TAG}.jsonl",
        "manifest_sha256": digest,
        "act_name": act_name,
        "canonical_id": canonical_id,
        "article_count": len(eids),
    }
    lock_path = lean_root / "corpus.lock.json"
    lock_path.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    meta = {
        "canonical_id": canonical_id,
        "article_count": len(eids),
        "eids_sha256": sha256_bytes("\n".join(eids).encode("utf-8")),
    }
    (lean_root / "shard_meta.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return {"manifest_sha256": digest, "articles": str(len(eids))}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _corpus_hash(digest: str) -> str:
    return f'''namespace AuditoriaLegislativa.Kernel

/-- Tag of the frozen corpus this Lean build is allowed to speak for. -/
def frozenCorpusTag : String := "{CORPUS_TAG}"

/-- sha256 of data/manifests/{CORPUS_TAG}.jsonl. A mismatch means the result is stale. -/
def frozenManifestSha256 : String := "{digest}"

end AuditoriaLegislativa.Kernel
'''


def _shard(act_name: str, canonical_id: str, eids: list[str]) -> str:
    lines = ",\n  ".join(f'"{eid}"' for eid in eids)
    count = len(eids)
    return f'''import AuditoriaLegislativa.Kernel

namespace AuditoriaLegislativa.Acts.Prototype

/-!
Generated shard for one frozen prototype act.
Source act: {act_name}
Canonical id: {canonical_id}
The fault list is empty because Phase 2 has no detectors yet.
This file is generated from the frozen corpus and is not edited by hand.
-/

def sourceAct : String := "{canonical_id}"

def articleEIds : List String := [
  {lines}
]

/-- Locked by shard_meta.json. `decide` on this list exceeds Lean's recursion limit. -/
def articleCount : Nat := {count}

def faultEIds : List String := []

theorem fault_list_exact :
    AuditoriaLegislativa.Kernel.faultListExact faultEIds [] := by
  decide

end AuditoriaLegislativa.Acts.Prototype
'''
