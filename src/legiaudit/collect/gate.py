"""Collect the contract-gate sample and write its report.

This is not the full crawl. It probes a seeded slice of the consolidated
sitemap, keeps 30 to 50 acts, and normalises those. The same contract check
and error-rate stop are what a later full crawl must call after each act.
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

import yaml

from legiaudit import PARSER_VERSION
from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.collect.checkpoint import FetchCheckpoint, checkpoint_path
from legiaudit.collect.gate_select import (
    ALGORITHM,
    DEFAULT_THRESHOLDS,
    EXTRA_PER_ROUND,
    FEEDERS,
    INITIAL_PROBES,
    MAX_PROBES,
    QUOTAS,
    RELAXED_THRESHOLDS,
    SEED,
    SERIES_EXTRA,
    SERIES_YEAR,
    TARGET_MAX,
    TARGET_MIN,
    assign,
    pool_for,
    rank_key,
    shortfalls,
)
from legiaudit.collect.prototype import _one_act, load_or_fetch
from legiaudit.contracts.check import (
    MAX_FAIL_FRACTION,
    MIN_ACTS_BEFORE_STOP,
    ActCheck,
    check_payload,
    enforce_error_rate,
    failure_classes,
    should_stop,
)
from legiaudit.model.types import Act, CorpusManifestRow
from legiaudit.normalize.dre_tree import probe_counts
from legiaudit.normalize.identity import (
    canonical_identity,
    eli_url_from_diploma,
    file_stem,
    is_regional_diploma,
    number_from_diploma,
)
from legiaudit.paths import data_dir, repo_root
from legiaudit.sources.dre.client import DreClient, DreError, parse_consolidated_url
from legiaudit.sources.dre.sitemap import CONSOLIDATED_SITEMAP, parse_url_lastmod
from legiaudit.storage.client import Storage, put_raw
from legiaudit.storage.compress import compress_bytes, compress_json, decompress_json, dumps_canonical, sha256_bytes

CORPUS_TAG = "contract-gate"
SELECTION_REL = "config/contract_gate.yml"

# Measured on main before this change, against the pre-freeze gold.
BENCHMARK_BEFORE = {
    "precision": 0.9895,
    "recall": 0.9895,
    "structure": 0.867,
    "status": 0.9096,
    "matched": 188,
    "false_positives": 2,
    "passes": True,
}

# Filled once the gate run has shown what the client, normaliser or parser had to change.
FIXES: list[str] = [
    "A declaração de retificação often has an empty Numero. Its relation source id now uses the token "
    "unnumbered (pt:declaracao:unnumbered:dr{id}) instead of an empty path segment.",
    "Portaria series numbers are number/year/series from 2024, including a lettered supplement such as "
    "322-B/2024/1. That quota is filled from portarias of 2024 on, because a hash sample of every portaria "
    "stayed on the older two-part numbers.",
]
UNFIXABLE: list[str] = [
    "Every pre-1991 act in the probed slice carries a consolidation ELI stamped by DRE. "
    "The draw prefers a record with no ELI, and none was available, so pre_eli is the year "
    "(before 2 January 1991) rather than a missing identifier.",
]


def selection_path():
    return repo_root() / SELECTION_REL


def collect_contract_gate(storage: Storage, *, client: DreClient | None = None) -> dict[str, Any]:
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
        checkpoint = FetchCheckpoint(checkpoint_path(CORPUS_TAG))
        spec = _load_selection()
        probed_now = spec is None
        if spec is None:
            spec = _probe(
                dre,
                storage,
                checkpoint,
                sitemap_body,
                lastmods,
                sitemap_sha=sitemap_sha,
            )
            spec["requests_made"] = dre.requests_made
            _write_selection(spec)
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
        relations = []
        published: list[dict[str, Any]] = []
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
                corpus_tag=CORPUS_TAG,
            )
            relations.extend(act_relations)
            rows.extend(act_rows)
            summary["primary_stratum"] = spec_act.get("primary_stratum")
            summary["strata"] = list(spec_act.get("strata") or [])
            summary["why"] = spec_act.get("why")
            published.append({"act": act, "summary": summary, "relations": act_relations})
        _fill_references(published, rows)
        _write_relations(relations, rows, version_token=str(dre.version_token))
        rows.sort(key=lambda row: (row.canonical_id or "", row.role, row.sha256))
        manifest_bytes = _write_manifest(rows)
        checks = _checks_from_disk(published)
        stopped = False
        stop_message = ""
        try:
            enforce_error_rate(checks)
        except Exception as exc:
            from legiaudit.contracts.check import ContractGateStop

            if not isinstance(exc, ContractGateStop):
                raise
            stopped = True
            stop_message = str(exc)
        if probed_now:
            spec["requests_made"] = dre.requests_made
        else:
            spec["requests_made"] = int(spec.get("requests_made") or 0) + dre.requests_made
        report = _report(
            spec,
            published,
            checks,
            manifest_sha=sha256_bytes(manifest_bytes),
            stopped=stopped,
            stop_message=stop_message,
        )
        _write_reports(report)
        _write_selection(spec)
        return report
    finally:
        if own_client:
            dre.close()


def evaluate_committed() -> dict[str, Any]:
    """Re-check the committed gate corpus. No network."""
    spec = _load_selection()
    if spec is None:
        raise FileNotFoundError(SELECTION_REL)
    checks: list[ActCheck] = []
    relations_by_target: dict[str, list[dict[str, Any]]] = defaultdict(list)
    raw = compress_read_relations()
    for row in raw:
        relations_by_target[str(row["target_canonical_id"])].append(row)
    for spec_act in spec["acts"]:
        path = _act_path_for_url(spec_act)
        payload = decompress_json(path.read_bytes())
        relations = relations_by_target.get(str(payload["canonical_id"]), [])
        checks.append(check_payload(payload, relations))
    failed = sum(1 for item in checks if not item.passed)
    total = len(checks)
    fraction = failed / total if total else 0.0
    return {
        "acts": len(checks),
        "failed": failed,
        "fail_fraction": fraction,
        "hard_stop": should_stop(checks),
        "passes": (
            TARGET_MIN <= total <= TARGET_MAX and not should_stop(checks) and fraction <= MAX_FAIL_FRACTION
        ),
        "checks": checks,
    }


def compress_read_relations() -> list[dict[str, Any]]:
    path = data_dir() / "relations" / "contract-gate.jsonl.zst"
    blob = compress_bytes_read(path)
    rows = []
    for line in blob.splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def compress_bytes_read(path) -> bytes:
    from legiaudit.storage.compress import decompress_bytes

    return decompress_bytes(path.read_bytes())


def _load_selection() -> dict[str, Any] | None:
    path = selection_path()
    if not path.is_file():
        return None
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict) or not loaded.get("acts"):
        return None
    return loaded


def _write_selection(spec: dict[str, Any]) -> None:
    path = selection_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(spec, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def _excluded_urls() -> set[str]:
    scope = yaml.safe_load((repo_root() / "config" / "scope.yml").read_text(encoding="utf-8"))
    urls = set()
    for block in ("prototype", "citation_sample"):
        for act in scope[block]["acts"]:
            urls.add(str(act["url"]))
    return urls


def _sitemap_entries(sitemap_body: bytes) -> list[dict[str, Any]]:
    entries = []
    for url, lastmod in parse_url_lastmod(sitemap_body).items():
        try:
            tipo, _key, year, _frag = parse_consolidated_url(url)
        except DreError:
            continue
        entries.append(
            {
                "url": url,
                "tipo": tipo,
                "year": year,
                "lastmod": lastmod,
                "rank": rank_key(url),
                "pool": pool_for(tipo, year),
            }
        )
    return entries


def _probe(
    dre: DreClient,
    storage: Storage,
    checkpoint: FetchCheckpoint,
    sitemap_body: bytes,
    lastmods: dict[str, str | None],
    *,
    sitemap_sha: str,
) -> dict[str, Any]:
    excluded = _excluded_urls()
    entries = [row for row in _sitemap_entries(sitemap_body) if row["url"] not in excluded and row["lastmod"]]
    pools: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        pools[entry["pool"]].append(entry)
    pools["portaria_recent"] = [row for row in pools.get("portaria", []) if int(row["year"]) >= SERIES_YEAR]
    for pool in pools.values():
        pool.sort(key=lambda row: row["rank"])
    cursors = {name: 0 for name in pools}
    features: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    seen: set[str] = set()

    def pull(pool: str, count: int) -> None:
        rows = pools.get(pool, [])
        got = 0
        index = cursors.get(pool, 0)
        while index < len(rows) and got < count and len(seen) < MAX_PROBES:
            entry = rows[index]
            index += 1
            if entry["url"] in seen:
                continue
            seen.add(entry["url"])
            got += 1
            try:
                bundle = load_or_fetch(dre, storage, entry["url"], checkpoint)
                features.append(_feature(bundle, entry))
            except (DreError, OSError, ValueError, KeyError) as exc:
                failures.append({"url": entry["url"], "error": str(exc)[:300]})
        cursors[pool] = index

    for pool, count in INITIAL_PROBES.items():
        pull(pool, count)
    thresholds = dict(DEFAULT_THRESHOLDS)
    chosen = assign(features, thresholds)
    relaxed = False
    for _round in range(3):
        gaps = shortfalls(chosen)
        if not gaps or len(seen) >= MAX_PROBES:
            break
        for stratum in gaps:
            extra = SERIES_EXTRA if stratum == "portaria_series" else EXTRA_PER_ROUND
            for pool in FEEDERS[stratum]:
                pull(pool, extra)
                if len(seen) >= MAX_PROBES:
                    break
        chosen = assign(features, thresholds)
    if shortfalls(chosen):
        relaxed = True
        thresholds = dict(RELAXED_THRESHOLDS)
        chosen = assign(features, thresholds)
    if not (TARGET_MIN <= len(chosen) <= TARGET_MAX):
        raise RuntimeError(
            f"Contract-gate selection has {len(chosen)} acts; expected {TARGET_MIN} to {TARGET_MAX}. "
            f"Shortfalls: {shortfalls(chosen)}"
        )
    acts = []
    for row in chosen:
        acts.append(
            {
                "name": row["title"][:140],
                "url": row["url"],
                "primary_stratum": row["primary_stratum"],
                "strata": row["strata"],
                "why": row["why"],
                "rank": row["rank"],
                "tipo": row["tipo"],
                "number": row["number"],
                "year": row["year"],
                "region": row["region"],
                "has_eli": row["has_eli"],
                "articles": row["articles"],
                "text_chars": row["text_chars"],
                "annex_units": row["annex_units"],
                "table_headings": row["table_headings"],
                "html_tables": row["html_tables"],
                "rectifies": row["rectifies"],
                "republishes": row["republishes"],
            }
        )
    return {
        "seed": SEED,
        "corpus_tag": CORPUS_TAG,
        "algorithm": ALGORITHM.strip(),
        "thresholds": thresholds,
        "thresholds_relaxed": relaxed,
        "default_thresholds": DEFAULT_THRESHOLDS,
        "relaxed_thresholds": RELAXED_THRESHOLDS,
        "initial_probes": INITIAL_PROBES,
        "quotas": {name: quota for name, quota in QUOTAS},
        "sitemap_sha256": sitemap_sha,
        "sitemap_url": CONSOLIDATED_SITEMAP,
        "excluded_urls": len(excluded),
        "probes": len(seen),
        "probe_failures": failures,
        "shortfalls": shortfalls(chosen),
        "acts": acts,
    }


def _feature(bundle: dict[str, Any], entry: dict[str, Any]) -> dict[str, Any]:
    items = ((bundle["tree"].get("LegConsBase") or {}).get("List")) or []
    counts = probe_counts(items)
    number = number_from_diploma(bundle["diploma"])
    eli_url = eli_url_from_diploma(bundle["diploma"])
    _canonical, eli, _eli_type, region = canonical_identity(
        type_slug=bundle["tipo"],
        number=number,
        year=int(bundle["year"]),
        frag_id=str(bundle["frag_id"]),
        eli_url=eli_url,
        is_regional=is_regional_diploma(bundle["diploma"]),
    )
    detail = (bundle["diploma"].get("ConsolidadaConteudoDetalhe") or {})
    legis = detail.get("DiplomaLegis") or {}
    frag = detail.get("DiplomaFrag") or {}
    title = str(legis.get("ConteudoTitle") or frag.get("ConteudoTitle") or entry["url"])
    title = " ".join(title.split())
    rectifies, republishes = _correction_counts(bundle["timeline"])
    return {
        "url": entry["url"],
        "tipo": bundle["tipo"],
        "year": int(bundle["year"]),
        "number": number,
        "title": title,
        "rank": entry["rank"],
        "region": region,
        "has_eli": bool(eli),
        "articles": counts["articles"],
        "text_chars": counts["text_chars"],
        "annex_units": counts["annex_units"],
        "table_headings": counts["table_headings"],
        "html_tables": counts["html_tables"],
        "rectifies": rectifies,
        "republishes": republishes,
    }


def _correction_counts(timeline: dict[str, Any]) -> tuple[int, int]:
    from legiaudit.relations.timeline import _fold

    rectifies = 0
    republishes = 0
    for act in ((timeline.get("ModificacoesList") or {}).get("List")) or []:
        if act.get("IsDiplomaOriginal"):
            continue
        changes = ((act.get("ModificacaoList") or {}).get("List")) or []
        if not changes:
            blob = _fold(f"{act.get('TipoDiploma') or ''} {act.get('Title') or ''}")
            if "retific" in blob:
                rectifies += 1
            elif "republic" in blob:
                republishes += 1
            continue
        for change in changes:
            note = _fold(str(change.get("TipoModificacao") or ""))
            if "retific" in note:
                rectifies += 1
            elif "republic" in note:
                republishes += 1
    return rectifies, republishes


def _fill_references(published: list[dict[str, Any]], rows: list[CorpusManifestRow]) -> None:
    directory = data_dir() / "normalized" / "acts"
    loaded: list[tuple[Any, Act]] = []
    for path in sorted(directory.glob("*.json.zst")):
        loaded.append((path, Act.model_validate(decompress_json(path.read_bytes()))))
    index = CorpusIndex.from_acts([act for _path, act in loaded])
    gate_ids = {item["act"].canonical_id for item in published}
    rewritten: dict[str, tuple[str, int, Act]] = {}
    for path, act in loaded:
        if act.canonical_id not in gate_ids:
            continue
        act.references = extract_references(act, index)
        compressed, raw, digest = compress_json(act.model_dump(mode="json"))
        path.write_bytes(compressed)
        rewritten[act.canonical_id] = (digest, len(raw), act)
    for item in published:
        digest, size, act = rewritten[item["act"].canonical_id]
        item["act"] = act
        item["summary"]["references"] = len(act.references)
        item["summary"]["references_by_status"] = dict(
            sorted(
                (status, sum(1 for ref in act.references if ref.status and ref.status.value == status))
                for status in {ref.status.value for ref in act.references if ref.status}
            )
        )
        for row in rows:
            if row.role == "normalized" and row.canonical_id == act.canonical_id:
                row.sha256 = digest
                row.bytes = size


def _write_relations(relations: list, rows: list[CorpusManifestRow], *, version_token: str) -> None:
    rel = "data/relations/contract-gate.jsonl.zst"
    path = repo_root() / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [dumps_canonical(row.model_dump(mode="json")) for row in relations]
    raw = b"\n".join(lines) + (b"\n" if lines else b"")
    path.write_bytes(compress_bytes(raw))
    rows.append(
        CorpusManifestRow(
            corpus_tag=CORPUS_TAG,
            canonical_id=None,
            role="relations",
            sha256=sha256_bytes(raw),
            url=None,
            fetched_at=datetime.now(UTC),
            version_token=version_token,
            sitemap_lastmod=None,
            storage_key=None,
            repo_path=rel,
            bytes=len(raw),
            source="repo",
        )
    )


def _write_manifest(rows: list[CorpusManifestRow]) -> bytes:
    manifest_bytes = b"".join(dumps_canonical(row.model_dump(mode="json")) + b"\n" for row in rows)
    path = data_dir() / "manifests" / f"{CORPUS_TAG}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(manifest_bytes)
    return manifest_bytes


def _checks_from_disk(published: list[dict[str, Any]]) -> list[ActCheck]:
    checks = []
    for item in published:
        act = item["act"]
        payload = json.loads(dumps_canonical(act.model_dump(mode="json")))
        relations = [json.loads(dumps_canonical(row.model_dump(mode="json"))) for row in item["relations"]]
        checks.append(check_payload(payload, relations))
    return checks


def _report(
    spec: dict[str, Any],
    published: list[dict[str, Any]],
    checks: list[ActCheck],
    *,
    manifest_sha: str,
    stopped: bool,
    stop_message: str,
) -> dict[str, Any]:
    from legiaudit.contracts.check import Failure, _mark_contracts

    by_id = {item.canonical_id: item for item in checks}
    act_rows = []
    for item in published:
        summary = item["summary"]
        check = by_id[summary["canonical_id"]]
        recorded = summary.get("references_by_status") or {}
        if recorded != check.status_counts:
            check.failures.append(
                Failure(
                    "reference_status",
                    "Recorded status counts do not match the references",
                    json.dumps({"recorded": recorded, "counted": check.status_counts}, sort_keys=True),
                )
            )
            _mark_contracts(check)
        act_rows.append(
            {
                "name": summary.get("name"),
                "canonical_id": summary["canonical_id"],
                "source_url": summary["source_url"],
                "primary_stratum": summary.get("primary_stratum"),
                "strata": summary.get("strata") or [],
                "why": summary.get("why"),
                "articles": summary["articles"],
                "divisions": summary["divisions"],
                "relations": summary["relations"],
                "references": summary["references"],
                "references_by_status": check.status_counts,
                "passed": check.passed,
                "contracts": check.contracts,
                "failures": [
                    {"error_class": failure.error_class, "message": failure.message, "example": failure.example}
                    for failure in check.failures
                ],
                "explanations": check.explanations[:30],
                "version_token": summary["version_token"],
                "sitemap_lastmod": summary["sitemap_lastmod"],
            }
        )
    for row, check in zip(act_rows, checks, strict=True):
        row["passed"] = check.passed
        row["contracts"] = dict(check.contracts)
        row["failures"] = [
            {"error_class": failure.error_class, "message": failure.message, "example": failure.example}
            for failure in check.failures
        ]
    failed = sum(1 for row in act_rows if not row["passed"])
    total = len(act_rows)
    fraction = failed / total if total else 0.0
    hard_stop = should_stop(checks)
    benchmark_after = _benchmark_after()
    return {
        "corpus_tag": CORPUS_TAG,
        "seed": spec.get("seed", SEED),
        "algorithm": spec.get("algorithm", ALGORITHM.strip()),
        "thresholds": spec.get("thresholds"),
        "thresholds_relaxed": spec.get("thresholds_relaxed"),
        "quotas": spec.get("quotas"),
        "shortfalls": spec.get("shortfalls"),
        "probes": spec.get("probes"),
        "probe_failures": spec.get("probe_failures") or [],
        "excluded_urls": spec.get("excluded_urls"),
        "sitemap_sha256": spec.get("sitemap_sha256"),
        "manifest_sha256": manifest_sha,
        "manifest_path": "data/manifests/contract-gate.jsonl",
        "requests_made": spec.get("requests_made"),
        "acts_selected": total,
        "acts_failed": failed,
        "fail_fraction": round(fraction, 4),
        "max_fail_fraction": MAX_FAIL_FRACTION,
        "min_acts_before_stop": MIN_ACTS_BEFORE_STOP,
        "hard_stop": hard_stop or stopped,
        "hard_stop_message": stop_message,
        "passes": total >= TARGET_MIN and fraction <= MAX_FAIL_FRACTION and not hard_stop and not stopped,
        "by_stratum": _by_stratum(act_rows),
        "failure_classes": failure_classes(checks),
        "fixes": list(FIXES),
        "unfixable": list(UNFIXABLE),
        "benchmark_before": BENCHMARK_BEFORE,
        "benchmark_after": benchmark_after,
        "benchmark_moved": benchmark_after["precision"] != BENCHMARK_BEFORE["precision"]
        or benchmark_after["recall"] != BENCHMARK_BEFORE["recall"]
        or benchmark_after["structure"] != BENCHMARK_BEFORE["structure"]
        or benchmark_after["status"] != BENCHMARK_BEFORE["status"],
        "acts": act_rows,
    }


def _by_stratum(act_rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for row in act_rows:
        for stratum in row["strata"]:
            grouped[stratum].append(row["canonical_id"])
        grouped["primary:" + str(row["primary_stratum"])].append(row["canonical_id"])
    return {key: value for key, value in sorted(grouped.items())}


def _benchmark_after() -> dict[str, Any]:
    import importlib.util

    path = repo_root() / "scripts" / "score_citations.py"
    spec = importlib.util.spec_from_file_location("score_citations", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load scripts/score_citations.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = module.score()
    return {
        "precision": report["precision"],
        "recall": report["recall"],
        "structure": report["structure"],
        "status": report["status"],
        "matched": report["matched"],
        "false_positives": report["false_positives"],
        "passes": report["passes"],
    }


def _write_reports(report: dict[str, Any]) -> None:
    directory = repo_root() / "reports"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "contract-gate.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (directory / "contract-gate.md").write_text(render_markdown(report), encoding="utf-8")


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Contract-test gate",
        "",
        f"Sample: **{report['acts_selected']}** consolidated acts. "
        f"Failed: **{report['acts_failed']}** ({report['fail_fraction']:.1%}). "
        f"Hard stop if more than {report['max_fail_fraction']:.0%} fail once "
        f"{report['min_acts_before_stop']} acts have been checked. "
        f"Gate: **{'pass' if report['passes'] else 'fail'}**.",
        "",
        "The full crawl calls `enforce_error_rate` after each normalised act",
        "and does not fetch the next act once that raises.",
        "",
        f"Requests made: **{report['requests_made']}**. "
        "That count is the HTTP calls of the process that wrote this corpus; checkpoint hits are not counted again. "
        f"Probes: {report['probes']}. "
        f"Sitemap sha256 `{report['sitemap_sha256']}`.",
        "",
        "## Selection",
        "",
        f"Seed: `{report['seed']}`.",
        "",
        report["algorithm"],
        "",
        "Thresholds used:",
        "",
        "```json",
        json.dumps(report["thresholds"], indent=2, sort_keys=True),
        "```",
        "",
        f"Thresholds relaxed: {report['thresholds_relaxed']}.",
        "Shortfalls (primary quota minus filled): "
        + f"`{json.dumps(report['shortfalls'], sort_keys=True)}`.",
        "",
        "### By stratum",
        "",
        "An act is listed under every stratum it matches. `primary:` is the quota that claimed it.",
        "",
    ]
    for stratum, ids in report["by_stratum"].items():
        lines.append(f"- **{stratum}** ({len(ids)}): " + ", ".join(f"`{item}`" for item in ids))
    lines.extend(["", "### Acts", ""])
    for act in report["acts"]:
        contract_bits = ", ".join(f"{name} {state}" for name, state in act["contracts"].items())
        lines.append(
            f"- `{act['canonical_id']}` — {act['name']} — primary `{act['primary_stratum']}` — "
            f"{'pass' if act['passed'] else 'fail'}"
        )
        lines.append(f"  - {act['source_url']}")
        lines.append(f"  - {act['why']}")
        lines.append(f"  - contracts: {contract_bits}")
        if act["failures"]:
            for failure in act["failures"][:6]:
                lines.append(
                    f"  - failure `{failure['error_class']}`: {failure['message']} ({failure['example'][:120]})"
                )
    lines.extend(["", "## Failure classes", ""])
    if not report["failure_classes"]:
        lines.append("No contract failures.")
    for row in report["failure_classes"]:
        lines.append(
            f"- **{row['error_class']}**: {row['failures']} failures on {row['acts']} acts"
        )
        for example in row["examples"]:
            lines.append(
                f"  - `{example['canonical_id']}`: {example['message']} — {example['example'][:160]}"
            )
    lines.extend(["", "## Fixes", ""])
    if report["fixes"]:
        for fix in report["fixes"]:
            lines.append(f"- {fix}")
    else:
        lines.append("None yet. The report is rewritten when the collector runs.")
    lines.extend(["", "## Source-side or left as explained", ""])
    lines.append(
        "Numbering gaps and repeated labels are listed on each act as explanations "
        "when the DRE tree itself omits or repeats them. They are not contract failures."
    )
    if report["unfixable"]:
        lines.append("")
    for note in report["unfixable"]:
        lines.append(f"- {note}")
    before = report["benchmark_before"]
    after = report["benchmark_after"]
    lines.extend(
        [
            "",
            "## Citation benchmark",
            "",
            "Thresholds: precision ≥ 0.85, recall ≥ 0.80, structure ≥ 0.75, status ≥ 0.75.",
            "",
            f"- Before this change, on the pre-freeze gold: precision {before['precision']}, "
            f"recall {before['recall']}, structure {before['structure']}, status {before['status']} (pass).",
            f"- After, on the current gold: precision {after['precision']}, recall {after['recall']}, "
            f"structure {after['structure']}, status {after['status']} "
            f"({'pass' if after['passes'] else 'fail'}).",
            f"- Moved: {report['benchmark_moved']}.",
            "",
            "## Error-rate gate",
            "",
            f"`should_stop` is false until {report['min_acts_before_stop']} acts have been checked. "
            f"After that it is true when failed/total is above {report['max_fail_fraction']}. "
            f"This sample: {report['acts_failed']} / {report['acts_selected']} = {report['fail_fraction']}. "
            f"Hard stop fired: {report['hard_stop']}.",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def _act_path_for_url(spec_act: dict[str, Any]):
    """Resolve a selection row to its committed file via the normalised corpus."""
    # The selection stores the URL. The file name is the canonical id, which the
    # report and the act both carry. Fall back to scanning acts for the URL.
    acts_dir = data_dir() / "normalized" / "acts"
    url = spec_act["url"]
    for path in acts_dir.glob("*.json.zst"):
        payload = decompress_json(path.read_bytes())
        if payload.get("source_url") == url:
            return path
    raise FileNotFoundError(url)


def canonical_path(canonical_id: str):
    return data_dir() / "normalized" / "acts" / f"{file_stem(canonical_id)}.json.zst"
