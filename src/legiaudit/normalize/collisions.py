"""Canonical ids that two DRE diplomas would otherwise share.

The bare id (``eli/decregul/31/1983/p``) stays with the primary/latest
consolidation: the greatest ``DataUltimaConsolidada``, then the greatest
publication date, then the greatest ``DiplomaLegis`` id. Every other diploma
is stored as ``{base}~dr{DiplomaLegisId}`` (or ``{base}~frag{frag_id}`` when
that id is missing). A different source URL never overwrites an existing file.

The report ``reports/canonical-collisions.json`` under the crawl data directory
lists each collision so it can become an audit finding.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any

from legiaudit.normalize.identity import file_stem
from legiaudit.relations.timeline import retag_relation
from legiaudit.storage.compress import (
    compress_bytes,
    compress_json,
    decompress_bytes,
    decompress_json,
    dumps_canonical,
    sha256_bytes,
)

SCHEME = (
    "The bare canonical id is kept by the primary/latest consolidation: "
    "greatest DataUltimaConsolidada, then greatest publication date, then "
    "greatest DiplomaLegis id. Other diplomas that normalise to the same id "
    "are stored as {base}~dr{DiplomaLegisId}, or {base}~frag{frag_id} when the "
    "diploma id is missing. A different source URL never overwrites a stored act."
)
_SUFFIX = re.compile(r"(?:~dr[0-9]+|~frag[0-9A-Za-z]+|__[0-9]+)+$")
SENTINEL_YEAR = 1901


def claim_date(value: Any) -> str | None:
    """ISO date, or None for empty and pre-1901 DRE sentinels."""
    if value is None or value == "":
        return None
    if isinstance(value, date):
        parsed = value
    elif isinstance(value, str):
        head = value.strip()[:10]
        try:
            parsed = date.fromisoformat(head)
        except ValueError:
            return None
    else:
        return None
    if parsed.year < SENTINEL_YEAR:
        return None
    return parsed.isoformat()


def base_canonical_id(canonical_id: str) -> str:
    match = _SUFFIX.search(canonical_id)
    if not match:
        return canonical_id
    return canonical_id[: match.start()]


def disambiguated_canonical_id(base_id: str, claim: dict[str, Any], used: set[str]) -> str:
    legis = re.sub(r"\D", "", str(claim.get("diploma_legis_id") or ""))
    frag = re.sub(r"[^0-9A-Za-z]+", "", str(claim.get("frag_id") or "")) or "unknown"
    if legis:
        candidate = f"{base_id}~dr{legis}"
    else:
        candidate = f"{base_id}~frag{frag}"
    if candidate in used:
        candidate = f"{candidate}~frag{frag}"
    n = 2
    while candidate in used:
        candidate = f"{candidate}__{n}"
        n += 1
    return candidate


def assign_canonical_ids(claims: list[dict[str, Any]]) -> dict[str, str]:
    """Map source URL to canonical id. The ranking does not depend on arrival order."""
    groups: dict[str, dict[str, dict[str, Any]]] = {}
    for claim in claims:
        base = str(claim["base_id"])
        groups.setdefault(base, {})[str(claim["source_url"])] = claim
    assigned: dict[str, str] = {}
    for base, by_url in groups.items():
        ordered = sorted(by_url.values(), key=_rank, reverse=True)
        winner = ordered[0]
        assigned[str(winner["source_url"])] = base
        used = {base}
        for other in ordered[1:]:
            disambiguated = disambiguated_canonical_id(base, other, used)
            used.add(disambiguated)
            assigned[str(other["source_url"])] = disambiguated
    return assigned


def collision_report(claims: dict[str, dict[str, Any]]) -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for claim in claims.values():
        groups.setdefault(str(claim["base_id"]), []).append(claim)
    collisions = []
    for base in sorted(groups):
        group = groups[base]
        if len(group) < 2:
            continue
        ordered = sorted(group, key=lambda item: str(item.get("source_url") or ""))
        primary = next((item for item in ordered if item.get("assigned_id") == base), ordered[0])
        others = [item for item in ordered if item is not primary]
        collisions.append(
            {
                "base_id": base,
                "kept_by": "latest consolidation_date, then publication_date, then diploma legis id",
                "primary": _public_claim(primary),
                "others": [_public_claim(item) for item in others],
            }
        )
    return {"scheme": SCHEME, "collisions": collisions}


def claims_path(data_dir: Path) -> Path:
    return data_dir / "reports" / "canonical-claims.json"


def collisions_path(data_dir: Path) -> Path:
    return data_dir / "reports" / "canonical-collisions.json"


def guard_normalized_write(path: Path, source_url: str) -> None:
    """Refuse to replace an act file that belongs to a different source URL."""
    if not path.is_file():
        return
    try:
        existing = decompress_json(path.read_bytes())
    except (OSError, ValueError, json.JSONDecodeError):
        return
    if not isinstance(existing, dict):
        return
    existing_url = existing.get("source_url")
    if existing_url and existing_url != source_url:
        raise RuntimeError(
            f"Refusing to overwrite {existing.get('canonical_id')} stored for {existing_url}"
        )


def commit_canonical_claim(
    data_dir: Path,
    normalized_dir: Path,
    claim: dict[str, Any],
    *,
    update_progress: Any = None,
) -> str:
    """Remember one diploma and return the canonical id it must be stored under.

    If an earlier diploma now loses the bare id, its file is moved before the
    caller writes. The caller still has to write this diploma's file.
    """
    incoming = _normalise_claim(claim)
    state = _load_claims(data_dir)
    claims: dict[str, dict[str, Any]] = state["claims"]
    for path in _candidate_files(normalized_dir, incoming["base_id"]):
        payload = _read_act(path)
        if payload is None:
            continue
        url = str(payload.get("source_url") or "")
        if url and url not in claims:
            claims[url] = _claim_from_payload(payload)
    previous = dict(claims.get(incoming["source_url"]) or {})
    claims[incoming["source_url"]] = {
        **incoming,
        "assigned_id": previous.get("assigned_id"),
    }
    group = [item for item in claims.values() if item.get("base_id") == incoming["base_id"]]
    assigned = assign_canonical_ids(group)
    for url, new_id in assigned.items():
        if url == incoming["source_url"]:
            continue
        old_id = claims[url].get("assigned_id")
        claims[url]["assigned_id"] = new_id
        if old_id and old_id != new_id:
            fields = relocate_stored_act(normalized_dir, data_dir, str(old_id), new_id)
            if fields and update_progress is not None:
                update_progress(url, fields)
    new_id = assigned[incoming["source_url"]]
    old_self = previous.get("assigned_id")
    if old_self and old_self != new_id:
        delete_stored_act(normalized_dir, data_dir, str(old_self))
    target = _act_path(normalized_dir, new_id)
    guard_normalized_write(target, incoming["source_url"])
    claims[incoming["source_url"]]["assigned_id"] = new_id
    _save_claims(data_dir, claims)
    return new_id


def relocate_stored_act(
    normalized_dir: Path,
    data_dir: Path,
    old_id: str,
    new_id: str,
) -> dict[str, Any] | None:
    """Move one normalised act and retarget its relations. Returns the new digests."""
    if old_id == new_id:
        return None
    old_act = _act_path(normalized_dir, old_id)
    if not old_act.is_file():
        return None
    new_act = _act_path(normalized_dir, new_id)
    payload = decompress_json(old_act.read_bytes())
    if not isinstance(payload, dict):
        return None
    if new_act.is_file() and new_act.resolve() != old_act.resolve():
        guard_normalized_write(new_act, str(payload.get("source_url") or ""))
    payload["canonical_id"] = new_id
    compressed, raw, digest = compress_json(payload)
    new_act.parent.mkdir(parents=True, exist_ok=True)
    new_act.write_bytes(compressed)
    rel_sha = None
    rel_bytes = None
    rel_relpath = None
    old_rel = _relations_path(normalized_dir, old_id)
    new_rel = _relations_path(normalized_dir, new_id)
    if old_rel.is_file():
        rows = []
        blob_in = decompress_bytes(old_rel.read_bytes())
        for line in blob_in.splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if isinstance(row, dict):
                rows.append(retag_relation(row, new_id))
        rows.sort(key=lambda row: (row["target_canonical_id"], row["type"], row["source_canonical_id"], row["id"]))
        lines = [dumps_canonical(row) for row in rows]
        raw_rel = b"\n".join(lines) + (b"\n" if lines else b"")
        new_rel.parent.mkdir(parents=True, exist_ok=True)
        new_rel.write_bytes(compress_bytes(raw_rel))
        rel_sha = sha256_bytes(raw_rel)
        rel_bytes = len(raw_rel)
        rel_relpath = f"relations/{file_stem(new_id)}.jsonl.zst"
        if old_rel.resolve() != new_rel.resolve():
            old_rel.unlink()
    if old_act.resolve() != new_act.resolve():
        old_act.unlink()
    _delete_intermediate(data_dir, old_id)
    return {
        "canonical_id": new_id,
        "sha256": digest,
        "bytes": len(raw),
        "relpath": f"acts/{file_stem(new_id)}.json.zst",
        "relations_sha256": rel_sha,
        "relations_bytes": rel_bytes,
        "relations_relpath": rel_relpath,
    }


def delete_stored_act(normalized_dir: Path, data_dir: Path, canonical_id: str) -> None:
    for path in (_act_path(normalized_dir, canonical_id), _relations_path(normalized_dir, canonical_id)):
        path.unlink(missing_ok=True)
    _delete_intermediate(data_dir, canonical_id)


def _rank(claim: dict[str, Any]) -> tuple[str, str, int, str]:
    legis = re.sub(r"\D", "", str(claim.get("diploma_legis_id") or ""))
    return (
        str(claim.get("consolidation_date") or ""),
        str(claim.get("publication_date") or ""),
        int(legis or "0"),
        str(claim.get("source_url") or ""),
    )


def _normalise_claim(claim: dict[str, Any]) -> dict[str, Any]:
    return {
        "base_id": str(claim["base_id"]),
        "source_url": str(claim["source_url"]),
        "diploma_legis_id": str(claim.get("diploma_legis_id") or ""),
        "frag_id": str(claim.get("frag_id") or ""),
        "consolidation_date": claim_date(claim.get("consolidation_date")),
        "publication_date": claim_date(claim.get("publication_date")),
    }


def _claim_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    canonical_id = str(payload.get("canonical_id") or "")
    return {
        "base_id": base_canonical_id(canonical_id),
        "source_url": str(payload.get("source_url") or ""),
        "diploma_legis_id": str(payload.get("dr_diploma_legis_id") or ""),
        "frag_id": str(payload.get("dr_diploma_frag_id") or ""),
        "consolidation_date": claim_date(payload.get("consolidation_date")),
        "publication_date": claim_date(payload.get("publication_date")),
        "assigned_id": canonical_id,
    }


def _public_claim(claim: dict[str, Any]) -> dict[str, Any]:
    return {
        "canonical_id": claim.get("assigned_id"),
        "source_url": claim.get("source_url"),
        "diploma_legis_id": claim.get("diploma_legis_id"),
        "frag_id": claim.get("frag_id"),
        "consolidation_date": claim.get("consolidation_date"),
        "publication_date": claim.get("publication_date"),
    }


def _load_claims(data_dir: Path) -> dict[str, Any]:
    path = claims_path(data_dir)
    if not path.is_file():
        return {"scheme": SCHEME, "claims": {}}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"scheme": SCHEME, "claims": {}}
    claims = payload.get("claims") if isinstance(payload, dict) else None
    if not isinstance(claims, dict):
        claims = {}
    return {"scheme": SCHEME, "claims": claims}


def _save_claims(data_dir: Path, claims: dict[str, dict[str, Any]]) -> None:
    ordered = {url: claims[url] for url in sorted(claims)}
    _write_json(claims_path(data_dir), {"scheme": SCHEME, "claims": ordered})
    _write_json(collisions_path(data_dir), collision_report(ordered))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(raw, encoding="utf-8")
    os.replace(tmp, path)


def _candidate_files(normalized_dir: Path, base_id: str) -> list[Path]:
    acts = normalized_dir / "acts"
    if not acts.is_dir():
        return []
    stem = file_stem(base_id)
    found: list[Path] = []
    direct = acts / f"{stem}.json.zst"
    if direct.is_file():
        found.append(direct)
    found.extend(sorted(acts.glob(f"{stem}_dr*.json.zst")))
    found.extend(sorted(acts.glob(f"{stem}_frag*.json.zst")))
    unique: list[Path] = []
    seen: set[Path] = set()
    for path in found:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(path)
    return unique


def _read_act(path: Path) -> dict[str, Any] | None:
    try:
        payload = decompress_json(path.read_bytes())
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _act_path(normalized_dir: Path, canonical_id: str) -> Path:
    return normalized_dir / "acts" / f"{file_stem(canonical_id)}.json.zst"


def _relations_path(normalized_dir: Path, canonical_id: str) -> Path:
    return normalized_dir / "relations" / f"{file_stem(canonical_id)}.jsonl.zst"


def _delete_intermediate(data_dir: Path, canonical_id: str) -> None:
    path = data_dir / "intermediate" / f"{file_stem(canonical_id)}.json"
    path.unlink(missing_ok=True)
