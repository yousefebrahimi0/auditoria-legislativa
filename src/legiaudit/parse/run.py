"""Parse a frozen corpus release into trees, citations and resolved relations.

Full outputs go to ``--data-dir``, which must sit outside the release and
outside the git tree (a path under ``.local/`` or a directory elsewhere).
The release directory is only read, and only after ``SHA256SUMS`` matches.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import zstandard as zstd

from legiaudit.citations.extract import CorpusIndex, extract_references
from legiaudit.model.types import ReferenceStatus
from legiaudit.parse.release_io import ReleaseError, iter_members, load_release, verify_sha256sums
from legiaudit.parse.resolve import apply_pending_repeal, future_changes, resolve_relation_source
from legiaudit.parse.subset import in_ci_subset
from legiaudit.parse.tree import article_tree
from legiaudit.paths import repo_root
from legiaudit.storage.compress import sha256_bytes

STATUSES = [item.value for item in ReferenceStatus]


@dataclass
class ParseResult:
    summary: dict
    errors: list[str] = field(default_factory=list)


def parse_corpus(
    release_dir: Path,
    data_dir: Path,
    *,
    subset: str = "all",
    limit: int | None = None,
    as_of: date | None = None,
    summary_path: Path | None = None,
    with_benchmark: bool = False,
) -> ParseResult:
    release_dir = release_dir.resolve()
    data_dir = data_dir.resolve()
    _check_output_dir(release_dir, data_dir)
    try:
        hashes = verify_sha256sums(release_dir)
    except ReleaseError as exc:
        return ParseResult(summary={}, errors=[str(exc)])
    release = load_release(release_dir)
    read_on = as_of or _release_date(release)
    try:
        index, by_dr, relations, rules, selected = _load_index(
            release_dir, subset=subset, limit=limit, as_of=read_on
        )
    except ReleaseError as exc:
        return ParseResult(summary={}, errors=[str(exc)])
    if not selected:
        return ParseResult(summary={}, errors=["no acts selected"])
    data_dir.mkdir(parents=True, exist_ok=True)
    writers = {
        "trees.jsonl.zst": _Writer(data_dir / "trees.jsonl.zst"),
        "citations.jsonl.zst": _Writer(data_dir / "citations.jsonl.zst"),
        "relations.jsonl.zst": _Writer(data_dir / "relations.jsonl.zst"),
    }
    status_counts: Counter[str] = Counter()
    kind_counts: Counter[str] = Counter()
    region_counts: Counter[str] = Counter()
    type_counts: Counter[str] = Counter()
    unresolved: Counter[str] = Counter()
    internal_unresolved: Counter[str] = Counter()
    tree_kinds: Counter[str] = Counter()
    relation_status: Counter[str] = Counter()
    relation_absent: Counter[str] = Counter()
    errors: list[str] = []
    acts_written = 0
    alinea_count = 0
    division_eid_mismatches = 0
    try:
        for name, payload in iter_members(release_dir, "acts/"):
            try:
                act = json.loads(payload)
            except json.JSONDecodeError as exc:
                errors.append(f"{name}: {exc}")
                continue
            canonical = str(act.get("canonical_id") or "")
            if canonical not in selected:
                continue
            try:
                tree, citations = _parse_one(act, index, rules)
            except (KeyError, TypeError, ValueError) as exc:
                errors.append(f"{canonical}: {exc}")
                continue
            writers["trees.jsonl.zst"].write(tree)
            region = str(act.get("region") or "")
            type_slug = str(act.get("type_slug") or "")
            for citation in citations:
                citation["region"] = region
                citation["type_slug"] = type_slug
                writers["citations.jsonl.zst"].write(citation)
                status = str(citation.get("status") or "")
                status_counts[status] += 1
                kind_counts[str(citation.get("kind") or "")] += 1
                region_counts[region] += 1
                type_counts[type_slug] += 1
                if status in {"not_ingested", "external_named", "ambiguous", "missing", "unverifiable_structure"}:
                    key = _unresolved_target(citation)
                    if key is None:
                        internal_unresolved[status] += 1
                    else:
                        unresolved[key] += 1
            for node in tree["nodes"]:
                tree_kinds[node["kind"]] += 1
            alinea_count += int(tree["alinea_count"]) + int(tree["subalinea_count"])
            division_eid_mismatches += int(tree["division_eid_mismatches"])
            acts_written += 1
        for canonical in sorted(selected):
            for row in relations.get(canonical, []):
                source_id = str(row.get("source_canonical_id") or "")
                resolved_id, status = resolve_relation_source(source_id, index, by_dr)
                relation_status[status] += 1
                if status == "not_ingested":
                    relation_absent[_source_slug(source_id)] += 1
                writers["relations.jsonl.zst"].write(
                    {
                        "id": row.get("id"),
                        "type": row.get("type"),
                        "target_canonical_id": canonical,
                        "source_canonical_id": row.get("source_canonical_id"),
                        "resolved_source_id": resolved_id,
                        "status": status,
                        "effective_date": row.get("effective_date"),
                        "publication_date": row.get("publication_date"),
                        "affected_label": row.get("affected_label"),
                        "source_type": row.get("source_type"),
                        "source_number": row.get("source_number"),
                    }
                )
    finally:
        for writer in writers.values():
            writer.close()

    outputs = {name: writers[name].describe() for name in writers}
    manifest = {
        "release_id": release.get("release_id"),
        "release_sha256sums": hashes["sha256sums"],
        "release_json_sha256": hashes["release_json"],
        "as_of": read_on.isoformat(),
        "subset": subset,
        "limit": limit,
        "acts": acts_written,
        "outputs": outputs,
    }
    (data_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    total = sum(status_counts.values())
    resolved_like = (
        status_counts["resolved"] + status_counts["repealed"] + status_counts["pending_repeal"]
    )
    relation_total = sum(relation_status.values())
    summary = {
        "release_id": release.get("release_id"),
        "release_sha256sums": hashes["sha256sums"],
        "release_json_sha256": hashes["release_json"],
        "as_of": read_on.isoformat(),
        "subset": subset,
        "acts": acts_written,
        "acts_selected": len(selected),
        "citations": total,
        "resolution_rate": _rate(resolved_like, total),
        "resolution_rate_definition": (
            "(resolved + repealed + pending_repeal) / citations. "
            "A citation counts as resolved when the target provision is in the corpus, "
            "including when that provision is repealed or has a repeal that takes effect later."
        ),
        "by_status": {status: status_counts[status] for status in STATUSES},
        "by_kind": dict(kind_counts.most_common()),
        "by_region": dict(sorted(region_counts.items())),
        "by_type_slug": dict(type_counts.most_common()),
        "top_unresolved": [{"target": target, "count": count} for target, count in unresolved.most_common(30)],
        "internal_unresolved_by_status": dict(sorted(internal_unresolved.items())),
        "internal_unresolved_note": (
            "Citations whose target label is this act, or is only the word ambiguous, "
            "are counted here by status. top_unresolved lists named, numbered and canonical targets."
        ),
        "relations_not_ingested_by_slug": [
            {"slug": slug, "count": count} for slug, count in relation_absent.most_common(15)
        ],
        "relations": relation_total,
        "relations_by_status": dict(sorted(relation_status.items())),
        "relation_resolution_rate": _rate(relation_status["resolved"], relation_total),
        "tree_nodes_by_kind": dict(tree_kinds.most_common()),
        "alinea_nodes": alinea_count,
        "division_eid_mismatches": division_eid_mismatches,
        "division_eid_note": (
            "Division eIds are the stored normaliser ids, which use division_eid_base. "
            "Alíneas are {parent}__al_{letter} and subalíneas are {parent}__sub_{roman}."
        ),
        "outputs": outputs,
        "errors": errors[:50],
        "error_count": len(errors),
    }
    if with_benchmark:
        summary["benchmark"] = _benchmark_scores()
    (data_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    if summary_path is not None:
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        blob = json.dumps(summary, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        if summary_path.suffix == ".xz":
            import lzma

            summary_path.write_bytes(lzma.compress(blob, preset=9))
        else:
            summary_path.write_bytes(blob)
    return ParseResult(summary=summary, errors=errors)


def _parse_one(act: dict, index: CorpusIndex, rules) -> tuple[dict, list[dict]]:
    view = _view(act, keep_text=True)
    tree = article_tree(act)
    citations = []
    for ref in extract_references(view, index):
        article = _article_of(view, ref.source_eId)
        apply_pending_repeal(
            ref,
            rules,
            citing_article=None if article is None else article.number,
            citing_suffix=None if article is None else article.suffix,
        )
        dumped = ref.model_dump(mode="json")
        citations.append(
            {
                "act_id": act["canonical_id"],
                "id": dumped["id"],
                "source_eId": dumped["source_eId"],
                "raw": dumped["raw"],
                "start": dumped["start"],
                "end": dumped["end"],
                "status": dumped["status"],
                "target_canonical_id": dumped["target_canonical_id"],
                "target_eId": dumped["target_eId"],
                "target_label": (dumped.get("structure") or {}).get("target_act"),
                "structure": dumped["structure"],
                "note": dumped["note"],
                "kind": _kind(dumped),
            }
        )
    return tree, citations


def _load_index(release_dir: Path, *, subset: str, limit: int | None, as_of: date):
    lights = []
    by_dr_all: dict[str, list[str]] = {}
    for _name, payload in iter_members(release_dir, "acts/"):
        act = json.loads(payload)
        canonical = str(act.get("canonical_id") or "")
        if subset == "ci" and not in_ci_subset(canonical):
            continue
        if subset not in {"ci", "all"}:
            raise ReleaseError(f"unknown subset {subset}")
        view = _view(act, keep_text=False)
        lights.append(view)
        dr_id = str(act.get("dr_diploma_legis_id") or "")
        if dr_id:
            by_dr_all.setdefault(dr_id, []).append(canonical)
    lights.sort(key=lambda item: item.canonical_id)
    if limit is not None:
        lights = lights[:limit]
    selected = {item.canonical_id for item in lights}
    by_dr = {dr_id: [item for item in ids if item in selected] for dr_id, ids in by_dr_all.items()}
    by_dr = {dr_id: ids for dr_id, ids in by_dr.items() if ids}
    index = CorpusIndex.from_acts(lights)
    relations: dict[str, list[dict]] = {}
    flat: list[dict] = []
    for _name, payload in iter_members(release_dir, "relations/"):
        rows = [json.loads(line) for line in payload.splitlines() if line.strip()]
        if not rows:
            continue
        target = str(rows[0].get("target_canonical_id") or "")
        if target not in selected:
            continue
        kept = [_relation_fields(row) for row in rows]
        relations[target] = kept
        flat.extend(kept)
    return index, by_dr, relations, future_changes(flat, as_of), selected


def _relation_fields(row: dict) -> dict:
    return {
        "id": row.get("id"),
        "type": row.get("type"),
        "target_canonical_id": row.get("target_canonical_id"),
        "source_canonical_id": row.get("source_canonical_id"),
        "effective_date": row.get("effective_date"),
        "publication_date": row.get("publication_date"),
        "affected_label": row.get("affected_label"),
        "source_type": row.get("source_type"),
        "source_number": row.get("source_number"),
    }


def _view(act: dict, *, keep_text: bool):
    articles = []
    for article in act.get("articles") or []:
        numbers = []
        for number in article.get("numbers") or []:
            numbers.append(
                SimpleNamespace(
                    eId=str(number.get("eId") or ""),
                    number=str(number.get("number") or ""),
                    text=str(number.get("text") or "") if keep_text else "",
                )
            )
        articles.append(
            SimpleNamespace(
                eId=str(article.get("eId") or ""),
                body_id=str(article.get("body_id") or ""),
                number=str(article.get("number") or ""),
                suffix=article.get("suffix"),
                state=SimpleNamespace(value=str(article.get("state") or "unknown")),
                text=str(article.get("text") or "") if keep_text else "",
                numbers=numbers,
                numbers_split=bool(article.get("numbers_split")),
            )
        )
    return SimpleNamespace(
        canonical_id=str(act.get("canonical_id") or ""),
        type_slug=str(act.get("type_slug") or ""),
        number=str(act.get("number") or ""),
        year=act.get("year"),
        region=str(act.get("region") or "p"),
        title=str(act.get("title") or ""),
        approved_title=act.get("approved_title"),
        designacao=act.get("designacao"),
        numbering_bodies=[
            SimpleNamespace(
                id=str(body.get("id") or ""),
                kind=str(body.get("kind") or ""),
                title=str(body.get("title") or ""),
            )
            for body in act.get("numbering_bodies") or []
        ],
        articles=articles,
    )


def _article_of(view, source_eid: str):
    for article in view.articles:
        if article.eId == source_eid:
            return article
        for number in article.numbers:
            if number.eId == source_eid:
                return article
    return None


def _unresolved_target(citation: dict) -> str | None:
    label = str(citation.get("target_label") or "")
    if label.startswith(("named:", "external:", "eli/", "eu:", "pt:")):
        return label
    return None


def _source_slug(source_id: str) -> str:
    parts = source_id.split(":")
    if len(parts) >= 2 and parts[0] == "pt":
        return parts[1] or "unknown"
    return "other"


def _kind(dumped: dict) -> str:
    structure = dumped.get("structure") or {}
    label = str(structure.get("target_act") or "")
    relative = structure.get("relative")
    selectors = structure.get("selectors") or []
    if relative:
        return f"relative_{relative}"
    if label.startswith("eu:"):
        return "eu"
    if label.startswith("named:"):
        return "named"
    if label.startswith("external:"):
        return "external_numbered"
    if label == "ambiguous":
        return "ambiguous_target"
    if any(item.get("article_end") or item.get("number_end") or item.get("alinea_end") for item in selectors):
        return "range"
    if len(selectors) > 1:
        return "list"
    if any(item.get("alinea") and item.get("article") for item in selectors):
        return "nested"
    if any(item.get("article") for item in selectors):
        return "article"
    if label in {"this", ""} or label.startswith("eli/") or label.startswith("pt:"):
        return "act"
    return "other"


def _rate(part: int, total: int) -> float | None:
    if total == 0:
        return None
    return round(part / total, 4)


def _release_date(release: dict) -> date:
    raw = str(release.get("release_date") or "")
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return date(2026, 12, 17)


def _check_output_dir(release_dir: Path, data_dir: Path) -> None:
    if data_dir == release_dir or release_dir in data_dir.parents or data_dir in release_dir.parents:
        raise ReleaseError("data dir must not be the release directory or a parent or child of it")
    try:
        relative = data_dir.relative_to(repo_root().resolve())
    except ValueError:
        return
    if not relative.parts or relative.parts[0] != ".local":
        raise ReleaseError("full parse outputs stay out of git: use .local/ or a path outside the repository")


def _benchmark_scores() -> dict:
    import importlib.util

    path = repo_root() / "scripts" / "score_citations.py"
    spec = importlib.util.spec_from_file_location("score_citations_phase3", path)
    if spec is None or spec.loader is None:
        return {"error": "score script missing"}
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = module.score()
    keys = ("precision", "recall", "structure", "status", "passes", "matched", "false_positives", "by_tag")
    return {key: report[key] for key in keys}


class _Writer:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.rows = 0
        self._raw = path.open("wb")
        compressor = zstd.ZstdCompressor(level=3, threads=1, write_checksum=False, write_content_size=True)
        self._stream = compressor.stream_writer(self._raw)

    def write(self, payload: dict) -> None:
        blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        self._stream.write(blob + b"\n")
        self.rows += 1

    def close(self) -> None:
        self._stream.close()
        self._raw.close()

    def describe(self) -> dict:
        data = self.path.read_bytes()
        return {"bytes": len(data), "rows": self.rows, "sha256": sha256_bytes(data)}
