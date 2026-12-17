"""Rebuild normalised JSON from stored DRE responses. No network."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from legiaudit import PARSER_VERSION
from legiaudit.collect.checkpoint import FetchCheckpoint, checkpoint_path
from legiaudit.collect.full import (
    _sync_assigned_progress,
    _write_normalized_manifest,
    _write_relations,
    open_crawl_storage,
)
from legiaudit.contracts.check import check_payload, stored_canonical_id_failures
from legiaudit.model.types import Provenance, RawArtifact
from legiaudit.normalize.collisions import collisions_path, commit_canonical_claim, guard_normalized_write
from legiaudit.normalize.dre_tree import build_act
from legiaudit.normalize.identity import (
    canonical_identity,
    eli_url_from_diploma,
    file_stem,
    is_regional_diploma,
    number_from_diploma,
)
from legiaudit.relations.timeline import relations_from_timeline
from legiaudit.storage.client import Storage, meta_key_for
from legiaudit.storage.compress import compress_json, sha256_bytes

DEFAULT_CORPUS_TAG = "full-corpus"


def renormalize(
    data_dir: Path,
    *,
    corpus_tag: str | None = None,
    storage: Storage | None = None,
    normalized_dir: Path | None = None,
) -> dict[str, Any]:
    """Rewrite ``normalized/`` from the checkpoint and the stored raw JSON.

    The DRE client is not constructed. Canonical-id collisions are assigned
    with the same rule as ``collect-full``.
    """
    root = data_dir.resolve()
    tag = corpus_tag or _corpus_tag(root)
    checkpoint = FetchCheckpoint(checkpoint_path(tag, root / "checkpoints"))
    if not checkpoint.path.is_file():
        raise FileNotFoundError(f"No checkpoint at {checkpoint.path}")
    store = storage or open_crawl_storage(root)
    normalized = (normalized_dir or (root / "normalized")).resolve()
    normalized.mkdir(parents=True, exist_ok=True)
    (normalized / "acts").mkdir(parents=True, exist_ok=True)
    (normalized / "relations").mkdir(parents=True, exist_ok=True)
    discovery = _discovery(root)
    written: set[Path] = set()
    written_ids: list[str] = []
    failed: list[dict[str, str]] = []
    for page_url in sorted(checkpoint.entries):
        try:
            canonical_id, act_path, rel_path = _one(
                page_url,
                checkpoint=checkpoint,
                storage=store,
                normalized=normalized,
                data_dir=root,
                discovery=discovery,
            )
        except Exception as exc:
            failed.append({"url": page_url, "reason": f"{type(exc).__name__}: {exc}"})
            continue
        written.add(act_path.resolve())
        written.add(rel_path.resolve())
        written_ids.append(canonical_id)
    _delete_stale(normalized, root, written, set(written_ids))
    _write_normalized_manifest(root)
    dupes = stored_canonical_id_failures(normalized)
    report_path = collisions_path(root)
    return {
        "data_dir": str(root),
        "corpus_tag": tag,
        "normalized_dir": str(normalized),
        "acts": len(written_ids),
        "failed": failed,
        "collisions": _collision_count(report_path),
        "collision_report": str(report_path) if report_path.is_file() else None,
        "duplicate_canonical_ids": len(dupes),
    }


def _one(
    page_url: str,
    *,
    checkpoint: FetchCheckpoint,
    storage: Storage,
    normalized: Path,
    data_dir: Path,
    discovery: dict[str, Any],
) -> tuple[str, Path, Path]:
    bundle = checkpoint.load_stored_act(page_url, storage)
    if bundle is None:
        raise FileNotFoundError(f"Stored responses for {page_url} are incomplete")
    eli_url = eli_url_from_diploma(bundle["diploma"])
    number = number_from_diploma(bundle["diploma"])
    detail = bundle["diploma"].get("ConsolidadaConteudoDetalhe") or {}
    legis = detail.get("DiplomaLegis") or {}
    base_id, eli, eli_type, region = canonical_identity(
        type_slug=str(bundle["tipo"]),
        number=number,
        year=int(bundle["year"]) if bundle.get("year") is not None else None,
        frag_id=str(bundle["frag_id"]),
        eli_url=eli_url,
        is_regional=is_regional_diploma(bundle["diploma"]),
    )
    if region not in {"p", "a", "m"}:
        raise RuntimeError(f"Bad region {region} for {page_url}")
    canonical_id = commit_canonical_claim(
        data_dir,
        normalized,
        {
            "base_id": base_id,
            "source_url": page_url,
            "diploma_legis_id": str(legis.get("Id") or ""),
            "frag_id": str(bundle["frag_id"]),
            "consolidation_date": (bundle.get("tree") or {}).get("DataUltimaConsolidada"),
            "publication_date": legis.get("DataPublicacao"),
        },
        update_progress=lambda url, fields: _sync_assigned_progress(data_dir, url, fields),
    )
    lastmod = _lastmod(discovery, page_url)
    fetched_at = datetime.fromisoformat(str(bundle["fetched_at"]))
    entry = checkpoint.entries.get(page_url)
    roles = entry.get("roles") if isinstance(entry, dict) else {}
    if not isinstance(roles, dict):
        roles = {}
    artifacts = _artifacts(bundle, storage, fetched_at, lastmod, discovery, page_url, roles)
    act = build_act(
        bundle=bundle,
        artifacts=artifacts,
        canonical_id=canonical_id,
        eli=eli,
        eli_url=eli_url,
        eli_type=eli_type,
        region=region,  # type: ignore[arg-type]
        sitemap_lastmod=lastmod,
    )
    timeline = next(item for item in artifacts if item.role == "timeline")
    relations = relations_from_timeline(
        bundle["timeline"],
        target_canonical_id=act.canonical_id,
        provenance=timeline.provenance,
        version_token=act.version_token,
        sitemap_lastmod=lastmod,
    )
    stem = file_stem(act.canonical_id)
    act_path = normalized / "acts" / f"{stem}.json.zst"
    act_path.parent.mkdir(parents=True, exist_ok=True)
    guard_normalized_write(act_path, page_url)
    compressed, raw, digest = compress_json(act.model_dump(mode="json"))
    act_path.write_bytes(compressed)
    rel_sha, rel_bytes, rel_relpath = _write_relations(normalized, act.canonical_id, relations)
    rel_path = normalized / rel_relpath
    checked = check_payload(
        act.model_dump(mode="json"),
        [row.model_dump(mode="json") for row in relations],
    )
    _sync_assigned_progress(
        data_dir,
        page_url,
        {
            "status": "done",
            "reason": None,
            "region": str(act.region),
            "act_type": act.type_slug,
            "canonical_id": act.canonical_id,
            "contract_passed": checked.passed,
            "sha256": digest,
            "bytes": len(raw),
            "relpath": f"acts/{stem}.json.zst",
            "relations_sha256": rel_sha,
            "relations_bytes": rel_bytes,
            "relations_relpath": rel_relpath,
            "url": page_url,
        },
    )
    return act.canonical_id, act_path, rel_path


def _artifacts(
    bundle: dict[str, Any],
    storage: Storage,
    fetched_at: datetime,
    lastmod: date | None,
    discovery: dict[str, Any],
    page_url: str,
    roles: dict[str, Any],
) -> list[RawArtifact]:
    artifacts: list[RawArtifact] = []
    sitemap = _sitemap_artifact(discovery, page_url, bundle, lastmod)
    if sitemap is not None:
        artifacts.append(sitemap)
    for role in ("diploma", "tree", "timeline"):
        body, status = bundle["raw"][role]
        endpoint = str(bundle["endpoints"][role])
        info = roles.get(role) if isinstance(roles.get(role), dict) else {}
        key = str(info.get("storage_key") or "")
        meta: dict[str, Any] = {}
        meta_key = meta_key_for(key) if key else ""
        if key and storage.exists(meta_key):
            loaded = json.loads(storage.get_bytes(meta_key))
            if isinstance(loaded, dict):
                meta = loaded
        when = meta.get("fetched_at")
        stamp = datetime.fromisoformat(when) if isinstance(when, str) else fetched_at
        artifacts.append(
            RawArtifact(
                role=role,  # type: ignore[arg-type]
                provenance=Provenance(
                    url=endpoint,
                    fetched_at=stamp,
                    http_status=int(info.get("http_status") or status or 200),
                    version_token=str(meta.get("version_token") or bundle["version_token"]),
                    sitemap_lastmod=lastmod,
                    parser_version=PARSER_VERSION,
                    raw_sha256=str(meta.get("sha256") or sha256_bytes(body)),
                    storage_key=key,
                ),
            )
        )
    return artifacts


def _sitemap_artifact(
    discovery: dict[str, Any],
    page_url: str,
    bundle: dict[str, Any],
    lastmod: date | None,
) -> RawArtifact | None:
    act = discovery.get("acts", {}).get(page_url) or {}
    sitemap_url = act.get("sitemap_url")
    meta = discovery.get("sitemaps", {}).get(sitemap_url) if isinstance(sitemap_url, str) else None
    if not isinstance(meta, dict) or not meta.get("sha256") or not meta.get("storage_key"):
        return None
    fetched = meta.get("fetched_at")
    if not isinstance(fetched, str):
        fetched = str(bundle["fetched_at"])
    return RawArtifact(
        role="sitemap",
        provenance=Provenance(
            url=str(sitemap_url),
            fetched_at=datetime.fromisoformat(fetched),
            http_status=200,
            version_token=str(bundle["version_token"]),
            sitemap_lastmod=None,
            parser_version=PARSER_VERSION,
            raw_sha256=str(meta["sha256"]),
            storage_key=str(meta["storage_key"]),
        ),
    )


def _discovery(root: Path) -> dict[str, Any]:
    path = root / "discovery" / "manifest.json"
    if not path.is_file():
        return {"acts": {}, "sitemaps": {}}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"acts": {}, "sitemaps": {}}
    acts = {}
    for act in payload.get("acts") or []:
        if isinstance(act, dict) and isinstance(act.get("url"), str):
            acts[act["url"]] = act
    sitemaps = {}
    for item in payload.get("sitemaps") or []:
        if isinstance(item, dict) and isinstance(item.get("url"), str):
            sitemaps[item["url"]] = item
    return {"acts": acts, "sitemaps": sitemaps}


def _lastmod(discovery: dict[str, Any], page_url: str) -> date | None:
    act = discovery.get("acts", {}).get(page_url) or {}
    text = act.get("lastmod")
    if not isinstance(text, str) or not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _corpus_tag(root: Path) -> str:
    path = root / "progress" / "run.json"
    if path.is_file():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict) and isinstance(payload.get("corpus_tag"), str):
            return str(payload["corpus_tag"])
    return DEFAULT_CORPUS_TAG


def _delete_stale(normalized: Path, data_dir: Path, written: set[Path], canonical_ids: set[str]) -> None:
    for folder, pattern in (("acts", "*.json.zst"), ("relations", "*.jsonl.zst")):
        directory = normalized / folder
        if not directory.is_dir():
            continue
        for path in directory.glob(pattern):
            if path.resolve() not in written:
                path.unlink()
    stems = {file_stem(canonical_id) for canonical_id in canonical_ids}
    intermediate = data_dir / "intermediate"
    if intermediate.is_dir():
        for path in intermediate.glob("*.json"):
            if path.stem not in stems:
                path.unlink()


def _collision_count(path: Path) -> int:
    if not path.is_file():
        return 0
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0
    rows = payload.get("collisions") if isinstance(payload, dict) else None
    return len(rows) if isinstance(rows, list) else 0
