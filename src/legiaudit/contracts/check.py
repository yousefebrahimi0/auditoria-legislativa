"""Contracts for one normalised consolidated act.

The full crawl runs this same check after each act and stops when the share of
failing acts goes past the limit. Explanations (a numbering gap that the source
itself omits, a repealed article with no text) are recorded and do not count
as failures.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from legiaudit.model.schema_export import load_schema
from legiaudit.model.types import Act, Article, Division, NumberingBodyKind, ProvisionState, Relation
from legiaudit.normalize.dre_tree import division_eid_base
from legiaudit.normalize.numbering import explain_numbering

MAX_FAIL_FRACTION = 0.05
MIN_ACTS_BEFORE_STOP = 20

CONTRACTS = (
    "schema",
    "unique_stable_eids",
    "article_numbering",
    "division_nesting",
    "relation_targets",
    "version_and_lastmod",
    "article_text",
    "reference_spans",
    "status_counts",
    "annex_and_tables",
)

_SOURCE_ID = re.compile(r"^pt:[a-z0-9-]+:[^:\s]+:dr[0-9]+$")
_WS = re.compile(r"\s+")


class ContractGateStop(RuntimeError):
    """The error-rate hard stop. The crawl must not fetch another act after this."""

    def __init__(self, failed: int, total: int, fraction: float) -> None:
        self.failed = failed
        self.total = total
        self.fraction = fraction
        super().__init__(
            f"Contract gate hard stop: {failed} of {total} acts failed "
            f"({fraction:.1%}), above {MAX_FAIL_FRACTION:.0%} "
            f"after at least {MIN_ACTS_BEFORE_STOP} acts."
        )


@dataclass
class Failure:
    error_class: str
    message: str
    example: str


@dataclass
class ActCheck:
    canonical_id: str
    source_url: str
    failures: list[Failure] = field(default_factory=list)
    explanations: list[str] = field(default_factory=list)
    status_counts: dict[str, int] = field(default_factory=dict)
    contracts: dict[str, str] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return not self.failures


def should_stop(
    results: list[ActCheck],
    *,
    limit: float = MAX_FAIL_FRACTION,
    minimum: int = MIN_ACTS_BEFORE_STOP,
) -> bool:
    """True when the crawl must stop. Below `minimum` acts the rate is not enforced."""
    if len(results) < minimum:
        return False
    failed = sum(1 for result in results if not result.passed)
    return failed / len(results) > limit


def enforce_error_rate(results: list[ActCheck]) -> None:
    """Raise ContractGateStop when the hard stop trips. The full crawl calls this."""
    if should_stop(results):
        failed = sum(1 for result in results if not result.passed)
        raise ContractGateStop(failed, len(results), failed / len(results))


def check_payload(payload: dict[str, Any], relations: list[dict[str, Any]]) -> ActCheck:
    """Validate raw JSON, then the structural contracts."""
    act_id = str(payload.get("canonical_id") or "")
    source_url = str(payload.get("source_url") or "")
    result = ActCheck(canonical_id=act_id, source_url=source_url)
    schema_errors = _schema_errors(payload, relations)
    if schema_errors:
        for message in schema_errors[:8]:
            result.failures.append(Failure("schema", message, act_id))
        _mark_contracts(result)
        return result
    act = Act.model_validate(payload)
    parsed_relations = [Relation.model_validate(row) for row in relations]
    result.canonical_id = act.canonical_id
    result.source_url = act.source_url
    _eids(act, result)
    _numbering(act, result)
    _nesting(act, result)
    _relations(act, parsed_relations, result)
    _version(act, parsed_relations, result)
    _article_text(act, result)
    _references(act, result)
    _annex_tables(act, result)
    _mark_contracts(result)
    return result


def check_act(act: Act, relations: list[Relation]) -> ActCheck:
    payload = act.model_dump(mode="json")
    raw_relations = [row.model_dump(mode="json") for row in relations]
    return check_payload(payload, raw_relations)


def failure_classes(results: list[ActCheck], *, examples: int = 3) -> list[dict[str, Any]]:
    grouped: dict[str, list[Failure]] = {}
    owners: dict[str, list[str]] = {}
    for result in results:
        seen: set[str] = set()
        for failure in result.failures:
            grouped.setdefault(failure.error_class, []).append(failure)
            if failure.error_class not in seen:
                owners.setdefault(failure.error_class, []).append(result.canonical_id)
                seen.add(failure.error_class)
    report = []
    for name in sorted(grouped):
        report.append(
            {
                "error_class": name,
                "acts": len(owners[name]),
                "failures": len(grouped[name]),
                "examples": [],
            }
        )
    # Attach the act id of each example properly.
    for row in report:
        samples = []
        for result in results:
            for failure in result.failures:
                if failure.error_class != row["error_class"]:
                    continue
                samples.append(
                    {
                        "canonical_id": result.canonical_id,
                        "message": failure.message,
                        "example": failure.example,
                    }
                )
                if len(samples) >= examples:
                    break
            if len(samples) >= examples:
                break
        row["examples"] = samples
    return report


def _mark_contracts(result: ActCheck) -> None:
    failed = {item.error_class for item in result.failures}
    mapping = {
        "schema": {"schema"},
        "unique_stable_eids": {"duplicate_eid", "unstable_eid"},
        "article_numbering": {"numbering_unexplained", "dropped_article"},
        "division_nesting": {"division_nesting", "dropped_fragment"},
        "relation_targets": {"relation_target"},
        "version_and_lastmod": {"missing_version_token", "missing_lastmod"},
        "article_text": {"empty_article_text"},
        "reference_spans": {"reference_span"},
        "status_counts": {"reference_status"},
        "annex_and_tables": {"dropped_annex_or_table"},
    }
    for contract in CONTRACTS:
        classes = mapping[contract]
        result.contracts[contract] = "fail" if failed & classes else "pass"


def _schema_errors(payload: dict[str, Any], relations: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    act_validator = Draft202012Validator(load_schema("act.schema.json"))
    relation_validator = Draft202012Validator(load_schema("relation.schema.json"))
    for error in act_validator.iter_errors(payload):
        errors.append(f"{error.json_path}: {error.message}")
    try:
        Act.model_validate(payload)
    except Exception as exc:
        errors.append(str(exc).splitlines()[0][:300])
    for index, row in enumerate(relations, start=1):
        for error in relation_validator.iter_errors(row):
            errors.append(f"relation {index} {error.json_path}: {error.message}")
        try:
            Relation.model_validate(row)
        except Exception as exc:
            errors.append(f"relation {index}: {str(exc).splitlines()[0][:200]}")
    return errors


def _eids(act: Act, result: ActCheck) -> None:
    seen: set[str] = set()
    nodes: list[tuple[str, str]] = []
    for division in act.divisions:
        nodes.append((division.eId, f"division {division.label}"))
    for article in act.articles:
        nodes.append((article.eId, f"article {article.label}"))
        for number in article.numbers:
            nodes.append((number.eId, f"n.º {number.number} of {article.eId}"))
            if number.eId != f"{article.eId}__num_{number.number}":
                result.failures.append(
                    Failure("unstable_eid", "n.º eId does not follow the article eId", number.eId)
                )
    for eid, label in nodes:
        if eid in seen:
            result.failures.append(Failure("duplicate_eid", "eId is repeated", f"{eid} ({label})"))
        seen.add(eid)
    _collision(act.articles, result, _article_base, "article")
    _collision(act.divisions, result, _division_base, "division")
    annex_i = 0
    table_i = 0
    for body in act.numbering_bodies:
        if body.kind is NumberingBodyKind.approving_decree:
            expect = "dec"
        elif body.kind is NumberingBodyKind.annex:
            annex_i += 1
            expect = "anx" if annex_i == 1 else f"anx_{annex_i}"
        elif body.kind is NumberingBodyKind.table:
            table_i += 1
            expect = f"tab_{table_i}"
        else:
            expect = body.id
        if body.id != expect:
            result.failures.append(
                Failure("unstable_eid", f"numbering body id {body.id} is not the stable id {expect}", body.title)
            )


def _collision(nodes: list[Any], result: ActCheck, base_of: Any, kind: str) -> None:
    grouped: dict[str, list[Any]] = {}
    order: list[str] = []
    for node in nodes:
        base = base_of(node)
        if base not in grouped:
            order.append(base)
            grouped[base] = []
        grouped[base].append(node)
    for base in order:
        for index, node in enumerate(grouped[base], start=1):
            expect = base if index == 1 else f"{base}__{index}"
            if node.eId != expect:
                result.failures.append(
                    Failure(
                        "unstable_eid",
                        f"{kind} eId is not the stable form {expect}",
                        node.eId,
                    )
                )


def _article_base(article: Article) -> str:
    base = f"{article.body_id}__art_{article.number}"
    if article.suffix:
        base += f"-{article.suffix}"
    return base


def _division_base(division: Division) -> str:
    _stored, base = division_eid_base(division.body_id, division.kind, division.label)
    return base


def _numbering(act: Act, result: ActCheck) -> None:
    expected = [note.model_dump(mode="json") for note in explain_numbering(act.articles)]
    actual = [note.model_dump(mode="json") for note in act.numbering_notes]
    if actual != expected:
        result.failures.append(
            Failure(
                "numbering_unexplained",
                "Recorded numbering notes do not match the gaps and duplicates in the article list",
                act.canonical_id,
            )
        )
    else:
        for note in act.numbering_notes:
            if note.kind == "gap":
                shown = ", ".join(note.numbers[:12])
                extra = "" if len(note.numbers) <= 12 else f" (+{len(note.numbers) - 12})"
                result.explanations.append(
                    f"{note.body_id} omits articles {shown}{extra}: {note.reason}"
                )
            else:
                suffix = f"-{note.suffix}" if note.suffix else ""
                result.explanations.append(
                    f"{note.body_id} repeats artigo {note.numbers[0]}{suffix}: {note.reason}"
                )
    emitted = [article.source_fragment_id for article in act.articles]
    if emitted != _unique_stable(emitted):
        result.failures.append(
            Failure("dropped_article", "Article fragment ids are not unique", act.canonical_id)
        )
    if act.source_article_ids != emitted and set(act.source_article_ids) != set(emitted):
        missing = sorted(set(act.source_article_ids) - set(emitted))[:5]
        result.failures.append(
            Failure(
                "dropped_article",
                "A DRE article label was not emitted",
                ", ".join(missing) or act.canonical_id,
            )
        )
    elif sorted(act.source_article_ids) != sorted(emitted):
        result.failures.append(
            Failure("dropped_article", "Article fragment id list does not match the articles", act.canonical_id)
        )


def _unique_stable(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ok = True
    for value in values:
        if value in seen:
            ok = False
        seen.add(value)
    return values if ok else []


def _nesting(act: Act, result: ActCheck) -> None:
    nodes = [*act.divisions, *act.articles]
    by_frag = {node.source_fragment_id: node for node in nodes}
    by_eid = {node.eId: node for node in nodes}
    explained = {note.fragment_id for note in act.structure_notes}
    emitted = [node.source_fragment_id for node in nodes]
    if len(emitted) != len(set(emitted)):
        result.failures.append(Failure("dropped_fragment", "Fragment id emitted twice", act.canonical_id))
    source_ids = act.source_fragment_ids
    ids_match = set(source_ids) == set(emitted) and len(source_ids) == len(set(source_ids))
    if not ids_match:
        missing = sorted(set(act.source_fragment_ids) - set(emitted))[:5]
        result.failures.append(
            Failure(
                "dropped_fragment",
                "A DRE fragment was not emitted",
                ", ".join(missing) or act.canonical_id,
            )
        )
    for node in nodes:
        parent_id = node.source_parent_fragment_id
        if parent_id is None:
            if node.parent_eId is not None:
                result.failures.append(
                    Failure("division_nesting", "Root fragment has a parent eId", node.eId)
                )
            continue
        parent = by_frag.get(parent_id)
        if parent is None:
            if node.source_fragment_id not in explained or node.parent_eId is not None:
                result.failures.append(
                    Failure(
                        "division_nesting",
                        "Parent fragment is missing and not explained",
                        f"{node.eId} parent {parent_id}",
                    )
                )
            else:
                result.explanations.append(f"{node.eId} parent {parent_id} is not in the DRE tree")
            continue
        if node.parent_eId != parent.eId:
            result.failures.append(
                Failure(
                    "division_nesting",
                    "parent_eId does not match the DRE parent fragment",
                    node.eId,
                )
            )
    for node in nodes:
        seen: set[str] = set()
        current: Any = node
        while current is not None and current.parent_eId:
            if current.eId in seen:
                result.failures.append(Failure("division_nesting", "Parent chain cycles", node.eId))
                break
            seen.add(current.eId)
            current = by_eid.get(current.parent_eId)


def _relations(act: Act, relations: list[Relation], result: ActCheck) -> None:
    seen: set[str] = set()
    for relation in relations:
        if relation.target_canonical_id != act.canonical_id:
            result.failures.append(
                Failure(
                    "relation_target",
                    "Relation target is not this act",
                    f"{relation.id} -> {relation.target_canonical_id}",
                )
            )
        if not _SOURCE_ID.fullmatch(relation.source_canonical_id):
            result.failures.append(
                Failure("relation_target", "Source id is not pt:{type}:{number}:dr{id}", relation.source_canonical_id)
            )
        if not re.fullmatch(r"[0-9a-f]{16}", relation.id):
            result.failures.append(Failure("relation_target", "Relation id is not 16 hex chars", relation.id))
        if relation.id in seen:
            result.failures.append(Failure("relation_target", "Relation id is repeated", relation.id))
        seen.add(relation.id)
        if not relation.version_token.strip():
            result.failures.append(Failure("missing_version_token", "Relation has no versionToken", relation.id))
        if relation.sitemap_lastmod is None:
            result.failures.append(Failure("missing_lastmod", "Relation has no sitemap lastmod", relation.id))


def _version(act: Act, relations: list[Relation], result: ActCheck) -> None:
    del relations
    if not act.version_token.strip():
        result.failures.append(Failure("missing_version_token", "Act has no versionToken", act.canonical_id))
    if act.sitemap_lastmod is None:
        result.failures.append(Failure("missing_lastmod", "Act has no sitemap lastmod", act.canonical_id))


def _article_text(act: Act, result: ActCheck) -> None:
    for article in act.articles:
        has_text = bool(article.text.strip()) or any(number.text.strip() for number in article.numbers)
        if has_text:
            continue
        if article.state is not ProvisionState.in_force:
            result.explanations.append(f"{article.eId} has no text; state is {article.state.value}")
            continue
        if article.dre_notes:
            result.explanations.append(f"{article.eId} has no text; DRE notes explain it")
            continue
        result.failures.append(
            Failure("empty_article_text", "In-force article has no text and no note", article.eId)
        )


def _references(act: Act, result: ActCheck) -> None:
    units: dict[str, str] = {}
    for article in act.articles:
        units[article.eId] = article.text
        for number in article.numbers:
            units[number.eId] = number.text
    counts: Counter[str] = Counter()
    for reference in act.references:
        if reference.status is None:
            result.failures.append(Failure("reference_status", "Reference has no status", reference.id))
            continue
        counts[reference.status.value] += 1
        if reference.start is None or reference.end is None:
            result.failures.append(Failure("reference_span", "Reference has no offsets", reference.id))
            continue
        text = units.get(reference.source_eId)
        if text is None or not (0 <= reference.start <= reference.end <= len(text)):
            result.failures.append(
                Failure("reference_span", "Offsets fall outside the article text", reference.raw[:80])
            )
            continue
        if text[reference.start : reference.end] != reference.raw:
            result.failures.append(
                Failure("reference_span", "Span does not match the offsets", reference.raw[:80])
            )
    result.status_counts = dict(sorted(counts.items()))


def _annex_tables(act: Act, result: ActCheck) -> None:
    nodes = [*act.divisions, *act.articles]
    by_frag = {node.source_fragment_id: node for node in nodes}
    for unit in act.content_units:
        node = by_frag.get(unit.fragment_id)
        if node is None:
            result.failures.append(
                Failure("dropped_annex_or_table", f"{unit.role} fragment was not emitted", unit.label[:80])
            )
            continue
        kept = _squash(_kept_text(node))
        if unit.role in {"annex", "table"} and unit.source_text_chars >= 40 and len(kept) < 10:
            result.failures.append(
                Failure("dropped_annex_or_table", f"{unit.role} text was dropped", unit.label[:80])
            )
        for cell in unit.table_cells:
            squashed = _squash(cell)
            if len(squashed) >= 3 and squashed not in kept:
                result.failures.append(
                    Failure(
                        "dropped_annex_or_table",
                        "Table cell text is missing from the normalised text",
                        squashed[:80],
                    )
                )
                break


def _kept_text(node: Article | Division) -> str:
    if isinstance(node, Article):
        parts = [node.text, *[number.text for number in node.numbers]]
        return "\n".join(parts)
    return node.text or ""


def _squash(value: str) -> str:
    return _WS.sub(" ", value).strip()


def duplicate_canonical_id_failures(rows: list[dict[str, str]]) -> list[Failure]:
    """Fail when two stored acts use one canonical_id.

    ``rows`` items have ``canonical_id``, ``source_url`` and ``path``.
    """
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(row["canonical_id"], []).append(row)
    failures: list[Failure] = []
    for canonical_id in sorted(grouped):
        group = grouped[canonical_id]
        if len(group) < 2:
            continue
        sources = ", ".join(sorted({row["source_url"] or row["path"] for row in group}))
        failures.append(
            Failure(
                "duplicate_canonical_id",
                "Two stored acts share a canonical_id",
                f"{canonical_id} ({sources})",
            )
        )
    return failures


def stored_canonical_id_rows(normalized_dir: Path) -> list[dict[str, str]]:
    from legiaudit.storage.compress import decompress_json

    acts = normalized_dir / "acts"
    if not acts.is_dir():
        return []
    rows: list[dict[str, str]] = []
    for path in sorted(acts.glob("*.json.zst")):
        try:
            payload = decompress_json(path.read_bytes())
        except (OSError, ValueError, json.JSONDecodeError):
            rows.append({"canonical_id": "", "source_url": "", "path": str(path)})
            continue
        if not isinstance(payload, dict):
            rows.append({"canonical_id": "", "source_url": "", "path": str(path)})
            continue
        rows.append(
            {
                "canonical_id": str(payload.get("canonical_id") or ""),
                "source_url": str(payload.get("source_url") or ""),
                "path": str(path),
            }
        )
    return rows


def stored_canonical_id_failures(normalized_dir: Path) -> list[Failure]:
    return duplicate_canonical_id_failures(stored_canonical_id_rows(normalized_dir))


def evaluate_stored_acts(normalized_dir: Path) -> dict[str, Any]:
    """Re-check every act under ``normalized_dir``. No network and no sample-size gate."""
    from collections import defaultdict

    from legiaudit.storage.compress import decompress_bytes, decompress_json

    relations_by_target: dict[str, list[dict[str, Any]]] = defaultdict(list)
    relations_dir = normalized_dir / "relations"
    if relations_dir.is_dir():
        for path in sorted(relations_dir.glob("*.jsonl.zst")):
            try:
                blob = decompress_bytes(path.read_bytes())
            except (OSError, ValueError):
                continue
            for line in blob.splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                if isinstance(row, dict):
                    relations_by_target[str(row.get("target_canonical_id") or "")].append(row)
    checks: list[ActCheck] = []
    acts_dir = normalized_dir / "acts"
    paths = sorted(acts_dir.glob("*.json.zst")) if acts_dir.is_dir() else []
    for path in paths:
        payload = decompress_json(path.read_bytes())
        if not isinstance(payload, dict):
            payload = {}
        canonical_id = str(payload.get("canonical_id") or "")
        checks.append(check_payload(payload, relations_by_target.get(canonical_id, [])))
    dupes = stored_canonical_id_failures(normalized_dir)
    failed = sum(1 for item in checks if not item.passed)
    total = len(checks)
    return {
        "acts": total,
        "failed": failed,
        "fail_fraction": (failed / total) if total else 0.0,
        "duplicate_canonical_ids": len(dupes),
        "duplicate_examples": [item.example for item in dupes[:5]],
        "passes": failed == 0 and not dupes and total > 0,
    }
