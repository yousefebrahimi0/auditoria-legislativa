"""Fetch and normalise the three prototype codes."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml

from legiaudit import PARSER_VERSION
from legiaudit.collect.checkpoint import FetchCheckpoint, checkpoint_path
from legiaudit.model.types import Act, CorpusManifestRow, Provenance, RawArtifact, Relation
from legiaudit.normalize.collisions import guard_normalized_write
from legiaudit.normalize.dre_tree import build_act
from legiaudit.normalize.identity import (
    canonical_identity,
    eli_url_from_diploma,
    file_stem,
    is_regional_diploma,
    number_from_diploma,
)
from legiaudit.paths import data_dir, repo_root
from legiaudit.relations.timeline import relations_from_timeline
from legiaudit.sources.dre.client import DreClient, parse_consolidated_url
from legiaudit.sources.dre.sitemap import CONSOLIDATED_SITEMAP, parse_url_lastmod
from legiaudit.storage.client import Storage, put_raw
from legiaudit.storage.compress import compress_json, dumps_canonical, sha256_bytes

CORPUS_TAG = "prototype-3acts"


def load_prototype_spec() -> dict[str, Any]:
    scope = yaml.safe_load((repo_root() / "config" / "scope.yml").read_text(encoding="utf-8"))
    return scope["prototype"]


def collect_prototype(storage: Storage, *, client: DreClient | None = None) -> dict[str, Any]:
    spec = load_prototype_spec()
    own_client = client is None
    dre = client or DreClient()
    try:
        if not dre.version_token:
            dre.prepare()
        fetched_at = datetime.now(UTC)
        status, sitemap_body, sitemap_final = dre.fetch_bytes(CONSOLIDATED_SITEMAP)
        sitemap_sha, sitemap_key = put_raw(
            storage,
            source="dre",
            url=CONSOLIDATED_SITEMAP,
            body=sitemap_body,
            ext="xml",
            fetched_at=fetched_at,
            http_status=status,
            method="GET",
            content_type="application/xml",
            version_token=dre.version_token,
            sitemap_lastmod=None,
            parser_version=PARSER_VERSION,
            final_url=sitemap_final,
        )
        lastmods = parse_url_lastmod(sitemap_body)
        rows: list[CorpusManifestRow] = [
            CorpusManifestRow(
                corpus_tag=CORPUS_TAG,
                canonical_id=None,
                role="sitemap",
                sha256=sitemap_sha,
                url=CONSOLIDATED_SITEMAP,
                fetched_at=fetched_at,
                version_token=dre.version_token,
                sitemap_lastmod=None,
                storage_key=sitemap_key,
                repo_path=None,
                bytes=len(sitemap_body),
                source="dre",
            )
        ]
        acts: list[Act] = []
        relations: list[Relation] = []
        summaries: list[dict[str, Any]] = []
        checkpoint = FetchCheckpoint(checkpoint_path(CORPUS_TAG))
        for spec_act in spec["acts"]:
            act, act_relations, act_rows, summary = _one_act(
                dre,
                storage,
                spec_act,
                lastmods=lastmods,
                sitemap_sha=sitemap_sha,
                sitemap_key=sitemap_key,
                sitemap_fetched_at=fetched_at,
                checkpoint=checkpoint,
            )
            acts.append(act)
            relations.extend(act_relations)
            rows.extend(act_rows)
            summaries.append(summary)
        relations_path = data_dir() / "relations" / "relations.jsonl.zst"
        relations_path.parent.mkdir(parents=True, exist_ok=True)
        relation_lines = [dumps_canonical(row.model_dump(mode="json")) for row in relations]
        relation_raw = b"\n".join(relation_lines) + (b"\n" if relation_lines else b"")
        compressed, _raw, relation_sha = _compress_bytes(relation_raw)
        relations_path.write_bytes(compressed)
        rows.append(
            CorpusManifestRow(
                corpus_tag=CORPUS_TAG,
                canonical_id=None,
                role="relations",
                sha256=relation_sha,
                url=None,
                fetched_at=datetime.now(UTC),
                version_token=dre.version_token,
                sitemap_lastmod=None,
                storage_key=None,
                repo_path="data/relations/relations.jsonl.zst",
                bytes=len(relation_raw),
                source="repo",
            )
        )
        rows.sort(key=lambda row: (row.canonical_id or "", row.role, row.sha256))
        manifest_path = data_dir() / "manifests" / f"{CORPUS_TAG}.jsonl"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_bytes = b"".join(
            dumps_canonical(row.model_dump(mode="json")) + b"\n" for row in rows
        )
        manifest_path.write_bytes(manifest_bytes)
        report = {
            "corpus_tag": CORPUS_TAG,
            "version_token": dre.version_token,
            "manifest_sha256": sha256_bytes(manifest_bytes),
            "manifest_path": "data/manifests/prototype-3acts.jsonl",
            "acts": summaries,
        }
        report_path = repo_root() / "reports" / f"{CORPUS_TAG}.json"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return report
    finally:
        if own_client:
            dre.close()


def _compress_bytes(raw: bytes) -> tuple[bytes, bytes, str]:
    from legiaudit.storage.compress import compress_bytes

    return compress_bytes(raw), raw, sha256_bytes(raw)


def load_or_fetch(
    dre: DreClient,
    storage: Storage,
    page_url: str,
    checkpoint: FetchCheckpoint,
) -> dict[str, Any]:
    """Return the diploma, tree and timeline, using the per-act checkpoint when it is still valid."""
    tipo, key, year, frag_id = parse_consolidated_url(page_url)
    bundle = checkpoint.load_act(
        page_url,
        version_token=str(dre.version_token),
        storage=storage,
        tipo=tipo,
        key=key,
        year=year,
        frag_id=frag_id,
    )
    if bundle is None:
        bundle = dre.fetch_consolidated(page_url)
        fetched_at = datetime.fromisoformat(bundle["fetched_at"])
        stored_roles: dict[str, dict[str, Any]] = {}
        for role in ("diploma", "tree", "timeline"):
            body, status = bundle["raw"][role]
            endpoint = bundle["endpoints"][role]
            _digest, key = put_raw(
                storage,
                source="dre",
                url=endpoint,
                body=body,
                ext="json",
                fetched_at=fetched_at,
                http_status=status,
                method="POST",
                content_type="application/json",
                version_token=str(bundle["version_token"]),
                sitemap_lastmod=None,
                parser_version=PARSER_VERSION,
                final_url=endpoint,
            )
            stored_roles[role] = {"storage_key": key, "http_status": status}
        checkpoint.remember_act(
            page_url,
            version_token=str(bundle["version_token"]),
            fetched_at=bundle["fetched_at"],
            endpoints=dict(bundle["endpoints"]),
            roles=stored_roles,
        )
    return bundle


def _one_act(
    dre: DreClient,
    storage: Storage,
    spec_act: dict[str, Any],
    *,
    lastmods: dict[str, str | None],
    sitemap_sha: str,
    sitemap_key: str,
    sitemap_fetched_at: datetime,
    checkpoint: FetchCheckpoint,
    corpus_tag: str = CORPUS_TAG,
    normalized_dir: Path | None = None,
    resolve_canonical_id: Callable[[dict[str, Any]], str] | None = None,
) -> tuple[Act, list[Relation], list[CorpusManifestRow], dict[str, Any]]:
    page_url = str(spec_act["url"])
    bundle = load_or_fetch(dre, storage, page_url, checkpoint)
    fetched_at = datetime.fromisoformat(bundle["fetched_at"])
    lastmod_text = lastmods.get(page_url)
    lastmod = date.fromisoformat(lastmod_text) if lastmod_text else None
    artifacts: list[RawArtifact] = [
        RawArtifact(
            role="sitemap",
            provenance=Provenance(
                url=CONSOLIDATED_SITEMAP,
                fetched_at=sitemap_fetched_at,
                http_status=200,
                version_token=str(bundle["version_token"]),
                sitemap_lastmod=None,
                parser_version=PARSER_VERSION,
                raw_sha256=sitemap_sha,
                storage_key=sitemap_key,
            ),
        )
    ]
    rows: list[CorpusManifestRow] = []
    stored_roles: dict[str, dict[str, Any]] = {}
    for role in ("diploma", "tree", "timeline"):
        body, status = bundle["raw"][role]
        endpoint = bundle["endpoints"][role]
        digest, key = put_raw(
            storage,
            source="dre",
            url=endpoint,
            body=body,
            ext="json",
            fetched_at=fetched_at,
            http_status=status,
            method="POST",
            content_type="application/json",
            version_token=str(bundle["version_token"]),
            sitemap_lastmod=lastmod.isoformat() if lastmod else None,
            parser_version=PARSER_VERSION,
            final_url=endpoint,
        )
        provenance = Provenance(
            url=endpoint,
            fetched_at=fetched_at,
            http_status=status,
            version_token=str(bundle["version_token"]),
            sitemap_lastmod=lastmod,
            parser_version=PARSER_VERSION,
            raw_sha256=digest,
            storage_key=key,
        )
        artifacts.append(RawArtifact(role=role, provenance=provenance))  # type: ignore[arg-type]
        rows.append(
            CorpusManifestRow(
                corpus_tag=corpus_tag,
                canonical_id=None,
                role=role,  # type: ignore[arg-type]
                sha256=digest,
                url=endpoint,
                fetched_at=fetched_at,
                version_token=str(bundle["version_token"]),
                sitemap_lastmod=lastmod,
                storage_key=key,
                repo_path=None,
                bytes=len(body),
                source="dre",
            )
        )
        stored_roles[role] = {"storage_key": key, "http_status": status}
    checkpoint.remember_act(
        page_url,
        version_token=str(bundle["version_token"]),
        fetched_at=bundle["fetched_at"]
        if isinstance(bundle["fetched_at"], str)
        else fetched_at.isoformat(),
        endpoints=dict(bundle["endpoints"]),
        roles=stored_roles,
    )
    eli_url = eli_url_from_diploma(bundle["diploma"])
    number = number_from_diploma(bundle["diploma"])
    detail = bundle["diploma"].get("ConsolidadaConteudoDetalhe") or {}
    legis = detail.get("DiplomaLegis") or {}
    canonical_id, eli, eli_type, region = canonical_identity(
        type_slug=bundle["tipo"],
        number=number,
        year=int(bundle["year"]),
        frag_id=str(bundle["frag_id"]),
        eli_url=eli_url,
        is_regional=is_regional_diploma(bundle["diploma"]),
    )
    if resolve_canonical_id is not None:
        canonical_id = resolve_canonical_id(
            {
                "base_id": canonical_id,
                "source_url": page_url,
                "diploma_legis_id": str(legis.get("Id") or ""),
                "frag_id": str(bundle["frag_id"]),
                "consolidation_date": (bundle.get("tree") or {}).get("DataUltimaConsolidada"),
                "publication_date": legis.get("DataPublicacao"),
            }
        )
    if region not in {"p", "a", "m"}:
        raise RuntimeError(f"Bad region {region} for {page_url}")
    act = build_act(
        bundle=bundle,
        artifacts=artifacts,
        canonical_id=canonical_id,
        eli=eli,
        eli_url=eli_url,
        eli_type=eli_type,
        region=region,
        sitemap_lastmod=lastmod,
    )
    stem = file_stem(act.canonical_id)
    if normalized_dir is None:
        repo_path = f"data/normalized/acts/{stem}.json.zst"
        out = repo_root() / repo_path
    else:
        repo_path = f"acts/{stem}.json.zst"
        out = normalized_dir / repo_path
    out.parent.mkdir(parents=True, exist_ok=True)
    guard_normalized_write(out, page_url)
    compressed, raw, digest = compress_json(act.model_dump(mode="json"))
    out.write_bytes(compressed)
    for row in rows:
        row.canonical_id = act.canonical_id
    rows.append(
        CorpusManifestRow(
            corpus_tag=corpus_tag,
            canonical_id=act.canonical_id,
            role="normalized",
            sha256=digest,
            url=page_url,
            fetched_at=fetched_at,
            version_token=act.version_token,
            sitemap_lastmod=lastmod,
            storage_key=None,
            repo_path=repo_path,
            bytes=len(raw),
            source="repo",
        )
    )
    timeline_artifact = next(item for item in artifacts if item.role == "timeline")
    act_relations = relations_from_timeline(
        bundle["timeline"],
        target_canonical_id=act.canonical_id,
        provenance=timeline_artifact.provenance,
        version_token=act.version_token,
        sitemap_lastmod=lastmod,
    )
    summary = _summary(act, act_relations, spec_act)
    return act, act_relations, rows, summary


def _summary(act: Act, relations: list[Relation], spec_act: dict[str, Any]) -> dict[str, Any]:
    by_type: dict[str, int] = {}
    for relation in relations:
        by_type[relation.type.value] = by_type.get(relation.type.value, 0) + 1
    by_status: dict[str, int] = {}
    for reference in act.references:
        key = reference.status.value if reference.status else "unset"
        by_status[key] = by_status.get(key, 0) + 1
    by_state: dict[str, int] = {}
    for article in act.articles:
        by_state[article.state.value] = by_state.get(article.state.value, 0) + 1
    return {
        "name": spec_act.get("name"),
        "canonical_id": act.canonical_id,
        "eli": act.eli,
        "source_url": act.source_url,
        "divisions": len(act.divisions),
        "articles": len(act.articles),
        "numbers": sum(len(article.numbers) for article in act.articles),
        "numbering_bodies": [
            {"id": body.id, "kind": body.kind.value, "title": body.title}
            for body in act.numbering_bodies
        ],
        "article_states": by_state,
        "relations": len(relations),
        "relations_by_type": by_type,
        "references": len(act.references),
        "references_by_status": by_status,
        "approved_title": act.approved_title,
        "consolidation_date": act.consolidation_date.isoformat() if act.consolidation_date else None,
        "sitemap_lastmod": act.sitemap_lastmod.isoformat() if act.sitemap_lastmod else None,
        "version_token": act.version_token,
    }
