"""Resolve relation endpoints and future repeals onto the citation statuses.

Citation statuses stay the ten names in the data model. A relation source is
``resolved`` when one corpus canonical id matches, ``ambiguous`` when the
number matches more than one diploma (the Decreto Regulamentar n.º 31/83 pair
is the known case), and ``not_ingested`` when the numbered act is absent.

``pending_repeal`` is applied only when the citation would otherwise be
``resolved`` and a repeal or suspension in the relations takes effect after
the day the corpus was read.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from legiaudit.citations.extract import CorpusIndex, _citation_keys, _parse_number
from legiaudit.model.types import Reference, ReferenceStatus

_SOURCE = re.compile(r"^pt:([^:]+):([^:]*):dr(.+)$")
_ARTICLE = re.compile(r"artigos?\s+(\d+)\.º(?:-([A-Za-z]+))?", re.IGNORECASE)
_WHOLE = {"", "diploma", "todo o diploma", "integralmente"}


@dataclass(frozen=True)
class FutureChange:
    article: str | None
    suffix: str | None
    whole: bool
    effective: str
    relation_type: str


def resolve_relation_source(
    source_id: str,
    index: CorpusIndex,
    by_dr: dict[str, list[str]],
) -> tuple[str | None, str]:
    """Return ``(canonical id or None, status)`` for a relation's source act."""
    if source_id in index.by_id:
        return source_id, ReferenceStatus.resolved.value
    match = _SOURCE.fullmatch(source_id or "")
    if match is None:
        return None, ReferenceStatus.not_ingested.value
    slug, number, dr_id = match.group(1), match.group(2), match.group(3)
    by_legis = list(dict.fromkeys(by_dr.get(dr_id, [])))
    if len(by_legis) == 1:
        return by_legis[0], ReferenceStatus.resolved.value
    if len(by_legis) > 1:
        return None, ReferenceStatus.ambiguous.value
    found: list[str] = []
    token, year, tail, region = _parse_number(number)
    for key in _citation_keys(token, year, tail):
        found.extend(index.numbers.get((slug, key, region), []))
    unique = list(dict.fromkeys(found))
    if len(unique) == 1:
        return unique[0], ReferenceStatus.resolved.value
    if len(unique) > 1:
        return None, ReferenceStatus.ambiguous.value
    return None, ReferenceStatus.not_ingested.value


def future_changes(relations: list[dict], as_of: date) -> dict[str, list[FutureChange]]:
    """Repeals and suspensions whose effective date is after ``as_of``."""
    found: dict[str, list[FutureChange]] = defaultdict(list)
    for row in relations:
        if row.get("type") not in {"repeals", "suspends"}:
            continue
        effective = row.get("effective_date")
        if not isinstance(effective, str) or len(effective) < 10:
            continue
        try:
            when = date.fromisoformat(effective[:10])
        except ValueError:
            continue
        if when <= as_of:
            continue
        target = str(row.get("target_canonical_id") or "")
        if not target:
            continue
        label = str(row.get("affected_label") or "")
        articles = list(_ARTICLE.finditer(label))
        if not articles and _is_whole(label):
            found[target].append(
                FutureChange(None, None, True, when.isoformat(), str(row.get("type")))
            )
            continue
        for article in articles:
            suffix = article.group(2)
            found[target].append(
                FutureChange(
                    article.group(1),
                    suffix.upper() if suffix else None,
                    False,
                    when.isoformat(),
                    str(row.get("type")),
                )
            )
    return dict(found)


def apply_pending_repeal(
    ref: Reference,
    rules: dict[str, list[FutureChange]],
    *,
    citing_article: str | None,
    citing_suffix: str | None,
) -> None:
    if ref.status is not ReferenceStatus.resolved or not ref.target_canonical_id:
        return
    bucket = rules.get(ref.target_canonical_id)
    if not bucket:
        return
    article, suffix = _target_article(ref, citing_article, citing_suffix)
    for rule in bucket:
        same_article = article is not None and rule.article == article and rule.suffix == suffix
        if rule.whole or same_article:
            ref.status = ReferenceStatus.pending_repeal
            ref.note = f"effective {rule.effective} ({rule.relation_type})"
            return


def _target_article(ref: Reference, citing_article: str | None, citing_suffix: str | None):
    structure = ref.structure
    selector = structure.selectors[0] if structure and structure.selectors else None
    if selector is not None and selector.article:
        return selector.article, selector.suffix
    relative = structure.relative if structure else None
    if relative in {"this_article", "previous_number", "next_number", "previous_numbers", "this_act"}:
        if relative == "this_act":
            return None, None
        return citing_article, citing_suffix
    return None, None


def _is_whole(label: str) -> bool:
    folded = re.sub(r"\s+", " ", label).strip().lower()
    return folded in _WHOLE
