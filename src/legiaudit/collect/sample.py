"""Collect the named citation-sample acts. Not the full crawl.

The list is config/scope.yml `citation_sample`. Raw bytes stay on the local
backend. Normalised JSON is written beside the prototype acts, under its own
manifest and relations file, so the prototype corpus tag stays stable until a
later step fills references.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import yaml

from legiaudit import PARSER_VERSION
from legiaudit.collect.checkpoint import FetchCheckpoint, checkpoint_path
from legiaudit.collect.prototype import _one_act
from legiaudit.model.types import CorpusManifestRow
from legiaudit.paths import repo_root
from legiaudit.sources.dre.client import DreClient
from legiaudit.sources.dre.sitemap import CONSOLIDATED_SITEMAP, parse_url_lastmod
from legiaudit.storage.client import Storage, put_raw
from legiaudit.storage.compress import compress_bytes, dumps_canonical, sha256_bytes


def load_citation_sample_spec() -> dict[str, Any]:
    scope = yaml.safe_load((repo_root() / "config" / "scope.yml").read_text(encoding="utf-8"))
    return scope["citation_sample"]


def collect_citation_sample(storage: Storage, *, client: DreClient | None = None) -> dict[str, Any]:
    spec = load_citation_sample_spec()
    corpus_tag = str(spec["corpus_tag"])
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
                corpus_tag=corpus_tag,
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
        relations = []
        summaries: list[dict[str, Any]] = []
        checkpoint = FetchCheckpoint(checkpoint_path(corpus_tag))
        for spec_act in spec["acts"]:
            _act, act_relations, act_rows, summary = _one_act(
                dre,
                storage,
                spec_act,
                lastmods=lastmods,
                sitemap_sha=sitemap_sha,
                sitemap_key=sitemap_key,
                sitemap_fetched_at=fetched_at,
                checkpoint=checkpoint,
            )
            for row in act_rows:
                row.corpus_tag = corpus_tag
            relations.extend(act_relations)
            rows.extend(act_rows)
            summary["why"] = spec_act.get("why")
            summaries.append(summary)
        relations_rel = "data/relations/citation-sample.jsonl.zst"
        relations_path = repo_root() / relations_rel
        relations_path.parent.mkdir(parents=True, exist_ok=True)
        relation_lines = [dumps_canonical(row.model_dump(mode="json")) for row in relations]
        relation_raw = b"\n".join(relation_lines) + (b"\n" if relation_lines else b"")
        compressed = compress_bytes(relation_raw)
        relations_path.write_bytes(compressed)
        rows.append(
            CorpusManifestRow(
                corpus_tag=corpus_tag,
                canonical_id=None,
                role="relations",
                sha256=sha256_bytes(relation_raw),
                url=None,
                fetched_at=datetime.now(UTC),
                version_token=dre.version_token,
                sitemap_lastmod=None,
                storage_key=None,
                repo_path=relations_rel,
                bytes=len(relation_raw),
                source="repo",
            )
        )
        rows.sort(key=lambda row: (row.canonical_id or "", row.role, row.sha256))
        manifest_rel = f"data/manifests/{corpus_tag}.jsonl"
        manifest_path = repo_root() / manifest_rel
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_bytes = b"".join(dumps_canonical(row.model_dump(mode="json")) + b"\n" for row in rows)
        manifest_path.write_bytes(manifest_bytes)
        report = {
            "corpus_tag": corpus_tag,
            "version_token": dre.version_token,
            "manifest_sha256": sha256_bytes(manifest_bytes),
            "manifest_path": manifest_rel,
            "acts": summaries,
        }
        report_path = repo_root() / "reports" / f"{corpus_tag}.json"
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return report
    finally:
        if own_client:
            dre.close()
