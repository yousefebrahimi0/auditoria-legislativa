"""Run the Phase 4a detectors on a frozen release.

Full findings go to ``--data-dir`` (outside git). A compact report can be written
beside them or under ``reports/``. The release directory is not modified.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import zstandard as zstd

from legiaudit.citations.abbreviations import build_abbreviation_index
from legiaudit.citations.extract import CorpusIndex, extract_references, fold
from legiaudit.detect.broken import broken_reference_findings
from legiaudit.detect.common import DISCLAIMER
from legiaudit.detect.consolidation import consolidation_findings
from legiaudit.detect.dates import CORPUS_AS_OF
from legiaudit.detect.numbering import numbering_findings, numbering_rows
from legiaudit.detect.numbering_rules import article_faults
from legiaudit.detect.provisions import inline_numbers
from legiaudit.detect.stale import repealed_act_ids, stale_findings
from legiaudit.detect.temporal import temporal_findings
from legiaudit.model.types import AuditFinding
from legiaudit.parse.release_io import ReleaseError, iter_members, load_release, verify_sha256sums
from legiaudit.parse.resolve import resolve_relation_source
from legiaudit.parse.run import _check_output_dir, _view
from legiaudit.parse.subset import in_ci_subset
from legiaudit.storage.compress import sha256_bytes

_EXAMPLE_LIMIT = 30
_LEAN_MAX_ARTICLES = 40


def detect_with_index(
    release_dir: Path,
    data_dir: Path,
    *,
    subset: str = "all",
    proved: set[str] | None = None,
) -> dict:
    """Parse the release once and write candidate findings."""
    release_dir = release_dir.resolve()
    data_dir = data_dir.resolve()
    _check_output_dir(release_dir, data_dir)
    hashes = verify_sha256sums(release_dir)
    release_sha = hashes["sha256sums"]
    release = load_release(release_dir)
    if subset not in {"ci", "all"}:
        raise ReleaseError(f"unknown subset {subset}")
    lights = []
    catalogue: dict[str, list[dict]] = {}
    kept_relations: dict[str, list[dict]] = {}
    by_dr: dict[str, list[str]] = {}
    for _name, payload in iter_members(release_dir, "acts/"):
        act = json.loads(payload)
        canonical = str(act.get("canonical_id") or "")
        if subset == "ci" and not in_ci_subset(canonical):
            continue
        lights.append(_view(act, keep_text=False))
        catalogue[canonical] = _catalogue_articles(act)
        dr_id = str(act.get("dr_diploma_legis_id") or "")
        if dr_id:
            by_dr.setdefault(dr_id, []).append(canonical)
    selected = {item.canonical_id for item in lights}
    index = CorpusIndex.from_acts(lights)
    abbreviations = build_abbreviation_index(lights)
    by_source: dict[str, list[dict]] = {}
    for _name, payload in iter_members(release_dir, "relations/"):
        rows = [json.loads(line) for line in payload.splitlines() if line.strip()]
        if not rows:
            continue
        target = str(rows[0].get("target_canonical_id") or "")
        if target not in selected:
            continue
        kept = []
        for row in rows:
            kept.append(
                {
                    "id": row.get("id"),
                    "type": row.get("type"),
                    "source_canonical_id": row.get("source_canonical_id"),
                    "source_label": row.get("source_label"),
                    "target_canonical_id": row.get("target_canonical_id"),
                    "effective_date": row.get("effective_date"),
                    "publication_date": row.get("publication_date"),
                    "affected_label": row.get("affected_label"),
                }
            )
            source = str(row.get("source_canonical_id") or "")
            resolved, _status = resolve_relation_source(source, index, by_dr)
            if resolved in selected:
                by_source.setdefault(resolved, []).append(kept[-1])
        kept_relations[target] = kept
    data_dir.mkdir(parents=True, exist_ok=True)
    writer = _Writer(data_dir / "findings.jsonl.zst")
    by_detector: Counter[str] = Counter()
    by_class: Counter[str] = Counter()
    by_status: Counter[str] = Counter()
    by_type: Counter[str] = Counter()
    groups: Counter[str] = Counter()
    examples: list[dict] = []
    lean_bodies: list[dict] = []
    errors: list[str] = []
    acts = 0
    proved = proved or set()
    repealed_acts = repealed_act_ids(kept_relations)
    suppressed = _SuppressedSample()
    try:
        for _name, payload in iter_members(release_dir, "acts/"):
            try:
                act = json.loads(payload)
            except json.JSONDecodeError as exc:
                errors.append(str(exc))
                continue
            canonical = str(act.get("canonical_id") or "")
            if canonical not in selected:
                continue
            try:
                view = _view(act, keep_text=True)
                refs = extract_references(view, index)
                rows = broken_reference_findings(
                    act,
                    refs,
                    kept_relations.get(canonical, []),
                    release_sha,
                    catalogue,
                    index,
                    abbreviations,
                    kept_relations,
                    skipped=suppressed,
                )
                rows.extend(
                    numbering_findings(act, release_sha, proved, kept_relations.get(canonical, []))
                )
                rows.extend(
                    temporal_findings(act, kept_relations.get(canonical, []), release_sha, as_of=CORPUS_AS_OF)
                )
                rows.extend(
                    consolidation_findings(
                        act,
                        by_source.get(canonical, []),
                        kept_relations.get(canonical, []),
                        catalogue,
                        release_sha,
                        relations_by_target=kept_relations,
                    )
                )
                broken_spans = {
                    (str(item.eId or ""), item.span_start, item.span_end)
                    for item in rows
                    if item.detector == "broken_reference"
                }
                rows.extend(
                    stale_findings(act, refs, broken_spans, repealed_acts, release_sha)
                )
            except (TypeError, ValueError, KeyError) as exc:
                errors.append(f"{canonical}: {exc}")
                continue
            type_slug = str(act.get("type_slug") or "")
            for finding in rows:
                before = writer.rows
                writer.write(finding.model_dump(mode="json"))
                if writer.rows == before:
                    continue
                by_detector[finding.detector] += 1
                by_class[finding.taxonomy_class.value] += 1
                by_status[finding.status.value] += 1
                by_type[f"{finding.detector}|{type_slug}"] += 1
                if finding.detector == "broken_reference":
                    groups[finding.group_key] += 1
                if len(examples) < _EXAMPLE_LIMIT:
                    examples.append(_example(finding, type_slug))
            lean_bodies.extend(_lean_candidates(act))
            acts += 1
    finally:
        writer.close()
    described = writer.describe()
    summary = {
        "disclaimer": DISCLAIMER,
        "note": (
            "Every row is a candidate or, where noted, a Lean check that the extracted "
            "fault list matches the kernel. None of these findings is lawyer-reviewed "
            "and none is a published verdict."
        ),
        "release_id": release.get("release_id"),
        "release_sha256": release_sha,
        "as_of": CORPUS_AS_OF.isoformat(),
        "suppressed_self_reference_sample": _suppressed_sample(suppressed),
        "subset": subset,
        "acts": acts,
        "findings": described["rows"],
        "duplicate_rows_dropped": writer.dropped,
        "findings_sha256": described["sha256"],
        "findings_bytes": described["bytes"],
        "by_detector": dict(by_detector),
        "by_taxonomy_class": dict(by_class),
        "by_status": dict(by_status),
        "by_detector_and_act_type": dict(sorted(by_type.items())),
        "lean_proven": by_status.get("proven in Lean", 0),
        "top_grouped_broken_reference_targets": [
            {"group_key": key, "count": count} for key, count in groups.most_common(10)
        ],
        "examples": examples,
        "error_count": len(errors),
        "errors": errors[:20],
        "lean_bodies": lean_bodies,
    }
    (data_dir / "summary.json").write_text(
        json.dumps({key: value for key, value in summary.items() if key != "lean_bodies"}, indent=2, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    return summary


def lean_selection(bodies: list[dict], *, limit_faulty: int = 12, clean: int = 4) -> list[dict]:
    """Small bodies for the committed Lean shard. Large bodies stay candidates."""
    faulty = [item for item in bodies if item["faults"] and item["article_count"] <= _LEAN_MAX_ARTICLES]
    quiet = [item for item in bodies if not item["faults"] and 0 < item["article_count"] <= 15]
    faulty.sort(key=lambda item: (item["canonical_id"], item["body_id"]))
    quiet.sort(key=lambda item: (item["canonical_id"], item["body_id"]))
    return faulty[:limit_faulty] + quiet[:clean]


def _lean_candidates(act: dict) -> list[dict]:
    found = []
    for body_id, rows in numbering_rows(act).items():
        if len(rows) > _LEAN_MAX_ARTICLES:
            continue
        faults = article_faults(rows)
        found.append(
            {
                "canonical_id": act.get("canonical_id"),
                "body_id": body_id,
                "article_count": len(rows),
                "rows": [{"n": int(row["number"]), "suf": row["suffix"], "rev": bool(row["revoked"])} for row in rows],
                "faults": faults,
            }
        )
    return found


_SUPPRESSED_SEED = "auditoria-legislativa-phase4b-oversuppress-v1"
_SUPPRESSED_LIMIT = 40


class _SuppressedSample:
    """The 40 lowest hashes of citations the self-reference rule did not check."""

    def __init__(self) -> None:
        self.rows: list[tuple[str, dict]] = []
        self.count = 0

    def append(self, item: dict) -> None:
        self.count += 1
        blob = "\n".join([item.get("canonical_id", ""), item.get("eId", ""), item.get("quote", "")])
        digest = hashlib.sha256(f"{_SUPPRESSED_SEED}\n{blob}".encode()).hexdigest()
        self.rows.append((digest, item))
        self.rows.sort(key=lambda pair: pair[0])
        del self.rows[_SUPPRESSED_LIMIT:]


def _suppressed_sample(sample: _SuppressedSample) -> dict:
    return {
        "seed": _SUPPRESSED_SEED,
        "seen": sample.count,
        "kept": len(sample.rows),
        "rows": [item for _digest, item in sample.rows],
    }


def _example(finding: AuditFinding, type_slug: str) -> dict:
    return {
        "id": finding.id,
        "detector": finding.detector,
        "status": finding.status.value,
        "taxonomy_class": finding.taxonomy_class.value,
        "reference_status": None if finding.reference_status is None else finding.reference_status.value,
        "canonical_id": finding.canonical_id,
        "act_type": type_slug,
        "eId": finding.eId,
        "group_key": finding.group_key,
        "quote": finding.quote,
        "source_text": finding.evidence.source_text[:400],
        "target_text": finding.evidence.target_text,
        "absence_proof": finding.evidence.absence_proof,
        "dre_url": finding.evidence.dre_url,
        "disclaimer": finding.disclaimer,
    }


def _catalogue_articles(act: dict) -> list[dict]:
    """Article identity and state, without the full text, for cross-act checks."""
    rows = []
    for article in act.get("articles") or []:
        parts = [str(article.get("text") or "")]
        parts.extend(str(item.get("text") or "") for item in article.get("numbers") or [])
        blob = "\n".join(parts)
        glued = sorted(inline_numbers(blob), key=int)
        folded = fold(blob)
        rows.append(
            {
                "eId": article.get("eId"),
                "body_id": article.get("body_id"),
                "number": article.get("number"),
                "suffix": article.get("suffix"),
                "state": article.get("state"),
                "epigrafe": article.get("epigrafe"),
                "text": article.get("text") if article.get("state") in {"repealed", "suspended"} else "",
                "norm": folded[:1500],
                "norm_truncated": len(folded) > 1500,
                "numbers_split": bool(article.get("numbers_split")),
                "inline_numbers": glued,
                "numbers": [
                    {"number": item.get("number"), "eId": item.get("eId"), "text": ""}
                    for item in (article.get("numbers") or [])
                ],
            }
        )
    return rows


class _Writer:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.rows = 0
        self.dropped = 0
        self._seen: set[str] = set()
        self._raw = path.open("wb")
        compressor = zstd.ZstdCompressor(level=3, threads=1)
        self._stream = compressor.stream_writer(self._raw)

    def write(self, payload: dict) -> None:
        finding_id = str(payload.get("id") or "")
        if finding_id in self._seen:
            self.dropped += 1
            return
        self._seen.add(finding_id)
        blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        self._stream.write(blob + b"\n")
        self.rows += 1

    def close(self) -> None:
        self._stream.close()
        self._raw.close()

    def describe(self) -> dict:
        data = self.path.read_bytes()
        return {"bytes": len(data), "rows": self.rows, "sha256": sha256_bytes(data)}
