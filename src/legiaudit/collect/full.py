"""Resumable crawl of every current consolidated act.

Raw bytes stay in object storage (``LEGIAUDIT_STORAGE_DIR`` or ``<data-dir>/raw``).
Normalised JSON is written under ``--output-normalized-dir`` (default
``<data-dir>/normalized``), never into the committed ``data/`` tree. Progress is
one JSON file per act, replaced atomically, so a restart skips acts already
marked done and refetches only failures when ``--retry-failed`` is set.
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from legiaudit import PARSER_VERSION
from legiaudit.collect.checkpoint import FetchCheckpoint, checkpoint_path
from legiaudit.collect.discover import (
    FetchedSitemap,
    absent_status,
    acts_from_sitemaps,
    discover_sitemaps,
    discovery_sha256,
    load_sitemap_urls,
)
from legiaudit.collect.prototype import _one_act
from legiaudit.contracts.check import (
    ActCheck,
    ContractGateStop,
    Failure,
    check_payload,
    enforce_error_rate,
    stored_canonical_id_failures,
)
from legiaudit.model.types import Relation
from legiaudit.normalize.collisions import collisions_path, commit_canonical_claim
from legiaudit.normalize.identity import file_stem
from legiaudit.paths import repo_root
from legiaudit.sources.dre.client import DreClient, DreError
from legiaudit.storage.client import Storage, open_storage, put_raw, r2_env_status
from legiaudit.storage.compress import compress_bytes, dumps_canonical, sha256_bytes

DEFAULT_CORPUS_TAG = "full-corpus"
RESERVED_CORPUS_TAGS = frozenset({"prototype-3acts", "citation-sample", "contract-gate"})
_TAG_OK = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}")

_stop = False


def request_stop() -> None:
    """Ask the running crawl to finish the current act and save progress."""
    global _stop
    _stop = True


def default_data_dir() -> Path:
    return repo_root() / ".local" / "full"


@dataclass
class ActJob:
    url: str
    act_type: str
    region: str | None
    year: int
    frag_id: str
    key: str
    lastmod: str | None
    sitemap_url: str
    sitemap_sha256: str
    sitemap_storage_key: str
    sitemap_fetched_at: str


@dataclass
class ActResult:
    canonical_id: str
    region: str
    act_type: str
    payload: dict[str, Any]
    relations: list[dict[str, Any]]
    normalized_sha256: str
    normalized_bytes: int
    normalized_relpath: str
    relations_sha256: str | None = None
    relations_bytes: int | None = None
    relations_relpath: str | None = None


@dataclass
class CrawlContext:
    client: Any
    storage: Storage
    checkpoint: FetchCheckpoint
    normalized_dir: Path
    data_dir: Path
    corpus_tag: str
    lastmods: dict[str, str | None] = field(default_factory=dict)


ProcessAct = Callable[[ActJob, CrawlContext], ActResult]


def collect_full(
    *,
    corpus_tag: str = DEFAULT_CORPUS_TAG,
    data_dir: Path | None = None,
    resume: bool = True,
    limit: int | None = None,
    retry_failed: bool = False,
    output_normalized_dir: Path | None = None,
    client: DreClient | None = None,
    storage: Storage | None = None,
    process_act: ProcessAct | None = None,
    install_signals: bool = True,
) -> dict[str, Any]:
    """Discover the consolidated corpus and fetch up to ``limit`` acts that still need work."""
    global _stop
    _stop = False
    if limit is not None and limit < 0:
        raise ValueError("--limit must be zero or a positive integer")
    root = (data_dir or default_data_dir()).resolve()
    normalized = (output_normalized_dir or (root / "normalized")).resolve()
    assert_safe_output(corpus_tag, root, normalized)
    root.mkdir(parents=True, exist_ok=True)
    for name in ("raw", "intermediate", "checkpoints", "progress", "logs", "reports", "discovery"):
        (root / name).mkdir(parents=True, exist_ok=True)
    normalized.mkdir(parents=True, exist_ok=True)

    own_client = client is None
    dre = client or DreClient()
    store = storage or open_crawl_storage(root)
    processor = process_act or _process_act
    previous_handlers = _install_signals() if install_signals else {}
    run_started = time.monotonic()
    try:
        if not getattr(dre, "version_token", None):
            dre.prepare()
        fetched = _fetch_and_store_sitemaps(dre, store)
        acts = acts_from_sitemaps(fetched)
        digest = discovery_sha256(acts, fetched)
        _write_discovery_manifest(root, acts, fetched, digest)
        sitemap_meta = {item.url: item for item in fetched}
        entries = _sync_progress(root, acts, resume=resume)
        run = _load_run(root)
        if not resume or not run:
            run = _fresh_run(corpus_tag, digest)
        else:
            run = _continue_run(run, corpus_tag, digest)
        base_elapsed = float(run.get("elapsed_seconds") or 0)
        base_requests = int(run.get("requests_made") or 0)
        checks = _checks_from_progress(entries)
        log_path = root / "logs" / "crawl.jsonl"
        _log(log_path, "discover", total=len(acts), sha256=digest, resume=resume, limit=limit)
        if _over_error_rate(checks):
            run["hard_stop"] = True
            _persist_run(root, run, base_elapsed, base_requests, run_started, dre)
            _write_normalized_manifest(root)
            report = write_coverage(root, retry_failed=retry_failed, normalized_dir=normalized)
            report["hard_stop"] = True
            return report

        checkpoint = FetchCheckpoint(checkpoint_path(corpus_tag, root / "checkpoints"))
        ctx = CrawlContext(
            client=dre,
            storage=store,
            checkpoint=checkpoint,
            normalized_dir=normalized,
            data_dir=root,
            corpus_tag=corpus_tag,
            lastmods={str(act["url"]): act.get("lastmod") for act in acts},
        )
        processed = 0
        interrupted = False
        hard_stop = False
        for act in acts:
            if _stop:
                interrupted = True
                break
            if limit is not None and processed >= limit:
                break
            url = str(act["url"])
            entry = entries[url]
            if resume and entry.get("status") == "done":
                continue
            if resume and entry.get("status") == "failed" and not retry_failed:
                continue
            processed += 1
            entry["attempts"] = int(entry.get("attempts") or 0) + 1
            entry["updated_at"] = _now()
            _write_entry(root, entry)
            job = _job(act, sitemap_meta)
            try:
                result = processor(job, ctx)
                checked = check_payload(result.payload, result.relations)
                entry.update(
                    {
                        "status": "done",
                        "reason": None,
                        "region": result.region,
                        "act_type": result.act_type,
                        "canonical_id": result.canonical_id,
                        "contract_passed": checked.passed,
                        "sha256": result.normalized_sha256,
                        "bytes": result.normalized_bytes,
                        "relpath": result.normalized_relpath,
                        "relations_sha256": result.relations_sha256,
                        "relations_bytes": result.relations_bytes,
                        "relations_relpath": result.relations_relpath,
                        "updated_at": _now(),
                    }
                )
                _write_entry(root, entry)
                _write_intermediate(root, entry)
                checks[url] = checked
                _log(
                    log_path,
                    "act_done",
                    url=url,
                    canonical_id=result.canonical_id,
                    contract_passed=checked.passed,
                )
                _persist_run(root, run, base_elapsed, base_requests, run_started, dre)
                enforce_error_rate(list(checks.values()))
            except ContractGateStop:
                hard_stop = True
                run["hard_stop"] = True
                _log(log_path, "hard_stop", url=url, checked=len(checks))
                _persist_run(root, run, base_elapsed, base_requests, run_started, dre)
                break
            except Exception as exc:
                reason = f"{type(exc).__name__}: {exc}"
                entry.update({"status": "failed", "reason": reason[:500], "updated_at": _now()})
                entries[url] = entry
                _write_entry(root, entry)
                _log(log_path, "act_failed", url=url, reason=reason[:500])
                _persist_run(root, run, base_elapsed, base_requests, run_started, dre)
        else:
            interrupted = False
        if _stop:
            interrupted = True
        run["interrupted"] = interrupted
        run["hard_stop"] = hard_stop or bool(run.get("hard_stop"))
        _persist_run(root, run, base_elapsed, base_requests, run_started, dre)
        _write_normalized_manifest(root)
        report = write_coverage(root, retry_failed=retry_failed, normalized_dir=normalized)
        report["hard_stop"] = bool(run.get("hard_stop"))
        report["interrupted"] = interrupted
        _log(
            log_path,
            "finish",
            done=report["done"],
            failed=report["failed"],
            pending=report["pending"],
            interrupted=interrupted,
            hard_stop=report["hard_stop"],
        )
        return report
    finally:
        _restore_signals(previous_handlers)
        if own_client:
            dre.close()


def crawl_status(data_dir: Path | None = None, *, retry_failed: bool = False) -> dict[str, Any]:
    """Rewrite the coverage report from the progress files. Does not fetch."""
    root = (data_dir or default_data_dir()).resolve()
    progress = root / "progress"
    if not progress.is_dir() or not (progress / "run.json").is_file():
        raise FileNotFoundError(f"No crawl progress in {root}")
    _write_normalized_manifest(root)
    return write_coverage(root, retry_failed=retry_failed)


def write_coverage(
    root: Path,
    *,
    retry_failed: bool = False,
    normalized_dir: Path | None = None,
) -> dict[str, Any]:
    entries = _scoped_entries(root)
    run = _load_run(root) or {}
    counts = _counts(entries)
    elapsed = float(run.get("elapsed_seconds") or 0)
    finished = counts["done"] + counts["failed"]
    remaining = counts["pending"] + (counts["failed"] if retry_failed else 0)
    if finished and elapsed > 0:
        eta: float | None = elapsed / finished * remaining
    elif remaining == 0 and finished:
        eta = 0.0
    else:
        eta = None
    manifest_path = root / "reports" / "normalized-manifest.jsonl"
    manifest_sha = sha256_bytes(manifest_path.read_bytes()) if manifest_path.is_file() else None
    report: dict[str, Any] = {
        "corpus_tag": run.get("corpus_tag") or DEFAULT_CORPUS_TAG,
        "data_dir": str(root),
        "discovered": counts["discovered"],
        "done": counts["done"],
        "failed": counts["failed"],
        "pending": counts["pending"],
        "contract_failed": counts["contract_failed"],
        "by_region": counts["by_region"],
        "requests_made": int(run.get("requests_made") or 0),
        "elapsed_seconds": elapsed,
        "eta_seconds": eta,
        "hard_stop": bool(run.get("hard_stop")),
        "interrupted": bool(run.get("interrupted")),
        "discovery_sha256": run.get("discovery_sha256"),
        "normalized_manifest": str(manifest_path),
        "normalized_manifest_sha256": manifest_sha,
        "generated_at": _now(),
        "retry_failed": retry_failed,
    }
    norm = normalized_dir or (root / "normalized")
    collision_file = collisions_path(root)
    report["duplicate_canonical_ids"] = len(stored_canonical_id_failures(norm)) if norm.is_dir() else 0
    report["canonical_collisions"] = str(collision_file) if collision_file.is_file() else None
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    json_path = reports / "coverage.json"
    md_path = reports / "coverage.md"
    _write_json(json_path, report)
    md_path.write_text(_render_markdown(report), encoding="utf-8")
    report["coverage_json"] = str(json_path)
    report["coverage_markdown"] = str(md_path)
    return report


def assert_safe_output(corpus_tag: str, data_dir: Path, normalized: Path) -> None:
    if not _TAG_OK.fullmatch(corpus_tag):
        raise ValueError(f"Refusing corpus tag {corpus_tag!r}")
    if corpus_tag in RESERVED_CORPUS_TAGS:
        raise ValueError(
            f"Corpus tag {corpus_tag} is a committed sample "
            "(prototype-3acts, citation-sample, or contract-gate). "
            "collect-full will not overwrite it."
        )
    repo_data = (repo_root() / "data").resolve()
    for path in (data_dir, normalized):
        resolved = path.resolve()
        if resolved == repo_data or repo_data in resolved.parents:
            raise ValueError(
                f"{resolved} is inside the committed data/ tree. "
                "Use --data-dir (default .local/full), which is gitignored."
            )
        _assert_gitignored_if_inside_repo(resolved)


def open_crawl_storage(data_dir: Path) -> Storage:
    """R2 when configured, else ``LEGIAUDIT_STORAGE_DIR``, else ``<data-dir>/raw``."""
    present = r2_env_status()
    if any(present.values()):
        return open_storage()
    if os.environ.get("LEGIAUDIT_STORAGE_DIR"):
        return open_storage()
    return open_storage(data_dir / "raw")


def _process_act(job: ActJob, ctx: CrawlContext) -> ActResult:
    def resolve(claim: dict[str, Any]) -> str:
        return commit_canonical_claim(
            ctx.data_dir,
            ctx.normalized_dir,
            claim,
            update_progress=lambda url, fields: _sync_assigned_progress(ctx.data_dir, url, fields),
        )

    act, relations, rows, _summary = _one_act(
        ctx.client,
        ctx.storage,
        {"url": job.url, "name": job.act_type},
        lastmods=ctx.lastmods,
        sitemap_sha=job.sitemap_sha256,
        sitemap_key=job.sitemap_storage_key,
        sitemap_fetched_at=datetime.fromisoformat(job.sitemap_fetched_at),
        checkpoint=ctx.checkpoint,
        corpus_tag=ctx.corpus_tag,
        normalized_dir=ctx.normalized_dir,
        resolve_canonical_id=resolve,
    )
    rel_sha, rel_bytes, rel_path = _write_relations(ctx.normalized_dir, act.canonical_id, relations)
    normalized = next(row for row in rows if row.role == "normalized")
    return ActResult(
        canonical_id=act.canonical_id,
        region=str(act.region),
        act_type=act.type_slug,
        payload=act.model_dump(mode="json"),
        relations=[row.model_dump(mode="json") for row in relations],
        normalized_sha256=normalized.sha256,
        normalized_bytes=normalized.bytes,
        normalized_relpath=normalized.repo_path or "",
        relations_sha256=rel_sha,
        relations_bytes=rel_bytes,
        relations_relpath=rel_path,
    )


def _write_relations(
    normalized_dir: Path, canonical_id: str, relations: list[Relation]
) -> tuple[str, int, str]:
    stem = file_stem(canonical_id)
    rel = f"relations/{stem}.jsonl.zst"
    lines = [dumps_canonical(row.model_dump(mode="json")) for row in relations]
    raw = b"\n".join(lines) + (b"\n" if lines else b"")
    out = normalized_dir / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(compress_bytes(raw))
    return sha256_bytes(raw), len(raw), rel


def _fetch_and_store_sitemaps(client: Any, storage: Storage) -> list[FetchedSitemap]:
    index_url, consolidated_url = load_sitemap_urls()

    def fetch(url: str) -> tuple[int, bytes, str] | None:
        try:
            return client.fetch_bytes(url)
        except DreError as exc:
            if absent_status(exc) is not None:
                return None
            raise

    documents = discover_sitemaps(fetch, index_url=index_url, consolidated_url=consolidated_url)
    fetched_at = datetime.now(UTC)
    version = str(getattr(client, "version_token", None) or "")
    stored_docs: list[FetchedSitemap] = []
    for document in documents:
        digest, key = put_raw(
            storage,
            source="dre",
            url=document.url,
            body=document.body,
            ext="xml",
            fetched_at=fetched_at,
            http_status=document.status,
            method="GET",
            content_type="application/xml",
            version_token=version or None,
            sitemap_lastmod=None,
            parser_version=PARSER_VERSION,
            final_url=document.final_url,
        )
        if digest != document.sha256:
            raise DreError(f"Sitemap hash changed while storing {document.url}")
        stored_docs.append(
            replace(
                document,
                sha256=digest,
                storage_key=key,
                fetched_at=fetched_at.isoformat(),
            )
        )
    return stored_docs


def _write_discovery_manifest(
    root: Path, acts: list[dict[str, Any]], sitemaps: list[FetchedSitemap], digest: str
) -> None:
    files = []
    for item in sitemaps:
        files.append(
            {
                "bytes": len(item.body),
                "entries": item.entries,
                "fetched_at": item.fetched_at,
                "kind": item.kind,
                "sha256": item.sha256,
                "storage_key": item.storage_key,
                "url": item.url,
            }
        )
    payload = {
        "acts": acts,
        "sha256": digest,
        "sitemaps": files,
        "total": len(acts),
    }
    _write_json(root / "discovery" / "manifest.json", payload)


def _job(act: dict[str, Any], sitemaps: dict[str, FetchedSitemap]) -> ActJob:
    source = sitemaps[str(act["sitemap_url"])]
    return ActJob(
        url=str(act["url"]),
        act_type=str(act["act_type"]),
        region=act.get("region"),
        year=int(act["year"]),
        frag_id=str(act["frag_id"]),
        key=str(act["key"]),
        lastmod=act.get("lastmod"),
        sitemap_url=str(act["sitemap_url"]),
        sitemap_sha256=source.sha256,
        sitemap_storage_key=str(source.storage_key or ""),
        sitemap_fetched_at=str(source.fetched_at),
    )


def _sync_progress(root: Path, acts: list[dict[str, Any]], *, resume: bool) -> dict[str, dict[str, Any]]:
    progress_dir = root / "progress"
    if not resume and progress_dir.is_dir():
        for path in progress_dir.glob("*.json"):
            if path.name != "run.json":
                path.unlink()
    existing = _read_entries(root) if resume else {}
    keep = {str(act["url"]) for act in acts}
    for url in list(existing):
        if url not in keep:
            _progress_path(root, url).unlink(missing_ok=True)
            existing.pop(url, None)
    entries: dict[str, dict[str, Any]] = {}
    for act in acts:
        url = str(act["url"])
        current = existing.get(url) if resume else None
        if current and current.get("status") in {"done", "failed"}:
            current["act_type"] = act["act_type"]
            if not current.get("region"):
                current["region"] = act.get("region")
            current["url"] = url
            entries[url] = current
            continue
        if current and current.get("status") == "pending":
            current["act_type"] = act["act_type"]
            current["region"] = act.get("region")
            current["url"] = url
            entries[url] = current
            continue
        entry = _pending_entry(act)
        if current and current.get("attempts"):
            entry["attempts"] = current.get("attempts")
        entries[url] = entry
        _write_entry(root, entry)
    return entries


def _pending_entry(act: dict[str, Any]) -> dict[str, Any]:
    return {
        "act_type": act["act_type"],
        "attempts": 0,
        "bytes": None,
        "canonical_id": None,
        "contract_passed": None,
        "reason": None,
        "region": act.get("region"),
        "relations_bytes": None,
        "relations_relpath": None,
        "relations_sha256": None,
        "relpath": None,
        "sha256": None,
        "status": "pending",
        "updated_at": _now(),
        "url": act["url"],
    }


def _progress_path(root: Path, url: str) -> Path:
    digest = sha256_bytes(url.encode("utf-8"))[:20]
    return root / "progress" / f"{digest}.json"


def _write_entry(root: Path, entry: dict[str, Any]) -> None:
    _write_json(_progress_path(root, str(entry["url"])), entry)


def _sync_assigned_progress(root: Path, url: str, fields: dict[str, Any]) -> None:
    """Update a done act after its canonical id was disambiguated."""
    path = _progress_path(root, url)
    if not path.is_file():
        return
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return
    if not isinstance(entry, dict):
        return
    entry.update(fields)
    entry["updated_at"] = _now()
    _write_entry(root, entry)
    if entry.get("canonical_id"):
        _write_intermediate(root, entry)


def _read_entries(root: Path) -> dict[str, dict[str, Any]]:
    directory = root / "progress"
    found: dict[str, dict[str, Any]] = {}
    if not directory.is_dir():
        return found
    for path in sorted(directory.glob("*.json")):
        if path.name == "run.json":
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict) and isinstance(payload.get("url"), str):
            found[payload["url"]] = payload
    return found


def _run_path(root: Path) -> Path:
    return root / "progress" / "run.json"


def _load_run(root: Path) -> dict[str, Any] | None:
    path = _run_path(root)
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _fresh_run(corpus_tag: str, digest: str) -> dict[str, Any]:
    now = _now()
    return {
        "corpus_tag": corpus_tag,
        "discovery_sha256": digest,
        "elapsed_seconds": 0,
        "hard_stop": False,
        "interrupted": False,
        "requests_made": 0,
        "started_at": now,
        "updated_at": now,
    }


def _continue_run(run: dict[str, Any], corpus_tag: str, digest: str) -> dict[str, Any]:
    run["corpus_tag"] = corpus_tag
    run["discovery_sha256"] = digest
    run["hard_stop"] = False
    run["interrupted"] = False
    return run


def _persist_run(
    root: Path,
    run: dict[str, Any],
    base_elapsed: float,
    base_requests: int,
    run_started: float,
    client: Any,
) -> None:
    run["elapsed_seconds"] = base_elapsed + (time.monotonic() - run_started)
    run["requests_made"] = base_requests + int(getattr(client, "requests_made", 0) or 0)
    run["updated_at"] = _now()
    _write_json(_run_path(root), run)


def _checks_from_progress(entries: dict[str, dict[str, Any]]) -> dict[str, ActCheck]:
    checks: dict[str, ActCheck] = {}
    for url, entry in entries.items():
        if entry.get("status") != "done" or entry.get("contract_passed") is None:
            continue
        result = ActCheck(str(entry.get("canonical_id") or ""), url)
        if entry.get("contract_passed") is False:
            result.failures.append(Failure("prior_run", "failed the contract check on an earlier pass", url))
        checks[url] = result
    return checks


def _over_error_rate(checks: dict[str, ActCheck]) -> bool:
    try:
        enforce_error_rate(list(checks.values()))
    except ContractGateStop:
        return True
    return False


def _write_intermediate(root: Path, entry: dict[str, Any]) -> None:
    canonical = entry.get("canonical_id")
    if not isinstance(canonical, str) or not canonical:
        return
    payload = {
        "act_type": entry.get("act_type"),
        "canonical_id": canonical,
        "contract_passed": entry.get("contract_passed"),
        "region": entry.get("region"),
        "relpath": entry.get("relpath"),
        "sha256": entry.get("sha256"),
        "url": entry.get("url"),
    }
    _write_json(root / "intermediate" / f"{file_stem(canonical)}.json", payload)


def _manifest_urls(root: Path) -> set[str] | None:
    path = root / "discovery" / "manifest.json"
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    acts = payload.get("acts") if isinstance(payload, dict) else None
    if not isinstance(acts, list):
        return None
    return {str(act["url"]) for act in acts if isinstance(act, dict) and isinstance(act.get("url"), str)}


def _scoped_entries(root: Path) -> dict[str, dict[str, Any]]:
    entries = _read_entries(root)
    urls = _manifest_urls(root)
    if urls is None:
        return entries
    return {url: entry for url, entry in entries.items() if url in urls}


def _write_normalized_manifest(root: Path) -> None:
    rows = []
    for entry in _scoped_entries(root).values():
        if entry.get("status") != "done":
            continue
        canonical = entry.get("canonical_id")
        if entry.get("sha256") and entry.get("relpath"):
            rows.append(
                {
                    "bytes": entry.get("bytes"),
                    "canonical_id": canonical,
                    "relpath": entry.get("relpath"),
                    "role": "normalized",
                    "sha256": entry.get("sha256"),
                }
            )
        if entry.get("relations_sha256") and entry.get("relations_relpath"):
            rows.append(
                {
                    "bytes": entry.get("relations_bytes"),
                    "canonical_id": canonical,
                    "relpath": entry.get("relations_relpath"),
                    "role": "relations",
                    "sha256": entry.get("relations_sha256"),
                }
            )
    rows.sort(key=lambda row: (str(row.get("canonical_id")), str(row.get("role"))))
    path = root / "reports" / "normalized-manifest.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = b"".join(dumps_canonical(row) + b"\n" for row in rows)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, path)


def _counts(entries: dict[str, dict[str, Any]]) -> dict[str, Any]:
    by_region: dict[str, dict[str, dict[str, int]]] = {}
    done = failed = pending = contract_failed = 0
    for entry in entries.values():
        status = str(entry.get("status") or "pending")
        if status == "done":
            done += 1
            if entry.get("contract_passed") is False:
                contract_failed += 1
        elif status == "failed":
            failed += 1
        else:
            pending += 1
            status = "pending"
        region = entry.get("region") or "unresolved"
        act_type = str(entry.get("act_type") or "unknown")
        bucket = by_region.setdefault(str(region), {}).setdefault(
            act_type, {"done": 0, "failed": 0, "pending": 0}
        )
        bucket[status] = bucket.get(status, 0) + 1
    return {
        "discovered": len(entries),
        "done": done,
        "failed": failed,
        "pending": pending,
        "contract_failed": contract_failed,
        "by_region": by_region,
    }


def _render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Full-corpus coverage",
        "",
        f"- Corpus tag: {report['corpus_tag']}",
        f"- Discovered: {report['discovered']}",
        f"- Done: {report['done']}",
        f"- Failed: {report['failed']}",
        f"- Pending: {report['pending']}",
        f"- Contract failures: {report['contract_failed']}",
        f"- Requests: {report['requests_made']}",
        f"- Elapsed: {_format_duration(report['elapsed_seconds'])}",
        f"- ETA: {_format_duration(report['eta_seconds'])}",
        f"- Hard stop: {'yes' if report['hard_stop'] else 'no'}",
        f"- Interrupted: {'yes' if report['interrupted'] else 'no'}",
        f"- Discovery sha256: {report.get('discovery_sha256')}",
        "",
        "## By region and act type",
        "",
        "| Region | Act type | Done | Failed | Pending |",
        "| --- | --- | --- | --- | --- |",
    ]
    by_region = report.get("by_region") or {}
    for region in sorted(by_region):
        for act_type in sorted(by_region[region]):
            cell = by_region[region][act_type]
            done = cell.get("done", 0)
            failed = cell.get("failed", 0)
            pending = cell.get("pending", 0)
            lines.append(f"| {region} | {act_type} | {done} | {failed} | {pending} |")
    lines.append("")
    return "\n".join(lines)


def _format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "unknown"
    total = int(round(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes}m {secs}s"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _log(path: Path, event: str, **fields: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"event": event, "ts": _now(), **fields}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _assert_gitignored_if_inside_repo(path: Path) -> None:
    root = repo_root().resolve()
    resolved = path.resolve()
    if resolved != root and root not in resolved.parents:
        return
    rel = resolved.relative_to(root)
    completed = subprocess.run(
        ["git", "check-ignore", "-q", "--", str(rel)],
        cwd=root,
        check=False,
    )
    if completed.returncode != 0:
        raise ValueError(
            f"{resolved} is inside the repository and is not gitignored. "
            "The full crawl refuses to write raw data that git could commit. "
            "Use the default .local/full directory or a path outside the repo."
        )


def _install_signals() -> dict[int, Any]:
    previous: dict[int, Any] = {}

    def handler(signum: int, _frame: object) -> None:
        request_stop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            previous[sig] = signal.signal(sig, handler)
        except ValueError:
            continue
    return previous


def _restore_signals(previous: dict[int, Any]) -> None:
    for sig, old in previous.items():
        signal.signal(sig, old)
