"""Citations whose target article, n.º or alínea is missing or repealed.

Historical, redirected, saving and repealing clauses are not candidates.
A repealed target is its own class (``repealed_placeholder``), not a missing one.
Candidates are grouped by the target they name.
"""

from __future__ import annotations

import re

from legiaudit.citations.abbreviations import AbbreviationIndex
from legiaudit.detect.common import DISCLAIMER, FALSE_ALARM_NOTES, dedupe_findings, evidence, finding_id
from legiaudit.detect.foreign import SKIP, amending_sentence, explicit_self_citation, foreign_act
from legiaudit.detect.numbering_rules import looks_revoked
from legiaudit.detect.provisions import numbers_present
from legiaudit.model.types import AuditFinding, FindingStatus, ReferenceStatus, TaxonomyClass

_SKIP_STATUS = {
    "historical",
    "ambiguous",
    "eu",
    "external_named",
    "not_ingested",
    "unverifiable_structure",
    "pending_repeal",
}
_LINE = re.compile(r"(?m)^\s*([a-z])\)", re.IGNORECASE)


def broken_reference_findings(
    act: dict,
    refs: list,
    relations: list[dict],
    release_sha: str,
    catalogue: dict[str, list[dict]] | None = None,
    index=None,
    abbreviations: AbbreviationIndex | None = None,
    relation_index: dict[str, list[dict]] | None = None,
    skipped: list | None = None,
) -> list[AuditFinding]:
    """``catalogue`` maps a canonical id to its articles (body, number, suffix, state).

    A citation of another in-corpus act is checked against that act. A sentence
    that names another statute and cannot be attached produces no finding.
    """
    catalogue = catalogue or {}
    found: list[AuditFinding] = []
    for ref in refs:
        note = getattr(ref, "note", None) or (ref.get("note") if isinstance(ref, dict) else None)
        if note in FALSE_ALARM_NOTES:
            continue
        if _citing_repealed(act, ref):
            continue
        status = _status(ref)
        if status in _SKIP_STATUS or status is None:
            continue
        structure = _structure(ref)
        if structure is None:
            continue
        selectors = list(structure.get("selectors") or [])
        target_id = _target_id(act, structure)
        unit = _unit_text(act, ref)
        start = _field(ref, "start")
        end = _field(ref, "end")
        decided = foreign_act(
            citing_id=str(act.get("canonical_id") or ""),
            target=target_id,
            span=_raw(ref),
            prefix=unit[max(0, int(start or 0) - 400) : int(start or 0)] if start is not None else "",
            following=unit[int(end) : int(end) + 500] if end is not None else "",
            index=index,
            abbreviations=abbreviations,
            catalogue=catalogue,
            unit=unit,
            start=None if start is None else int(start),
            end=None if end is None else int(end),
            body_title=_body_title(act, ref),
        )
        if decided == SKIP:
            if skipped is not None:
                skipped.append(
                    {
                        "canonical_id": str(act.get("canonical_id") or ""),
                        "eId": str(_field(ref, "source_eId") or ""),
                        "quote": _raw(ref)[:240],
                        "window": unit[max(0, int(start or 0) - 120) : int(end or 0) + 180],
                    }
                )
            continue
        if decided:
            target_id = decided
        elif target_id in {"", "this", str(act.get("canonical_id") or "")} and not explicit_self_citation(
            _raw(ref), unit[int(end) : int(end) + 220] if end is not None else ""
        ) and _beyond_act(act, selectors):
            # The cited number sits past every article this act stores, and the
            # sentence did not say the citation is of this diploma.
            continue
        by_key = _index_articles(_articles_of(act, target_id, catalogue))
        if status == "missing":
            found.extend(
                _missing_articles(
                    act, ref, structure, selectors, target_id, by_key, relations, release_sha, relation_index
                )
            )
            continue
        if status == "repealed":
            row = _repealed(act, ref, structure, selectors, target_id, by_key, relations, release_sha)
            if row is not None:
                found.append(row)
            continue
        if status == "resolved":
            found.extend(
                _structure_holes(act, ref, structure, selectors, target_id, by_key, relations, release_sha)
            )
    return dedupe_findings(found)


def _articles_of(act: dict, target_id: str, catalogue: dict[str, list[dict]]) -> list[dict]:
    if not target_id or target_id == act.get("canonical_id"):
        return list(act.get("articles") or [])
    return list(catalogue.get(target_id) or [])


def _index_articles(articles: list[dict]) -> dict[tuple, list[dict]]:
    by_key: dict[tuple, list[dict]] = {}
    for article in articles:
        key = (article.get("body_id"), str(article.get("number")), article.get("suffix"))
        by_key.setdefault(key, []).append(article)
    return by_key


def _missing_articles(
    act, ref, structure, selectors, target_id, by_key, relations, release_sha, relation_index=None
):
    body = structure.get("numbering_body")
    rows = []
    pointed = [item for item in selectors if item.get("article")] or [{}]
    for selector in pointed:
        number = str(selector.get("article") or "")
        if not number:
            continue
        suffix = _longer_suffix(act, ref, number, selector.get("suffix"))
        if _locate(by_key, body, number, suffix):
            continue
        key = f"{target_id}|art:{number}|suf:{suffix or ''}"
        rels = _relations_for(act, relations, relation_index, target_id)
        rows.append(
            _make(
                act,
                ref,
                target_id=target_id,
                eid=None,
                quote=_raw(ref),
                taxonomy=_missing_class(act, ref, rels, number),
                reference_status=ReferenceStatus.missing,
                group_key=key,
                source=_source_text(act, ref),
                target_text=None,
                absence=_absence(act, body, number, suffix, by_key),
                relations=_related(relations, target_id, number),
                release_sha=release_sha,
                summary=(
                    f"Suspected missing artigo {number}{('-' + suffix) if suffix else ''}.º. "
                    "Candidate only, not a reviewed verdict."
                ),
            )
        )
    return rows


def _repealed(act, ref, structure, selectors, target_id, by_key, relations, release_sha):
    selector = next((item for item in selectors if item.get("article")), None)
    body = structure.get("numbering_body")
    article = None
    if selector and selector.get("article"):
        suffix = _longer_suffix(act, ref, str(selector["article"]), selector.get("suffix"))
        hits = _locate(by_key, body, str(selector["article"]), suffix)
        article = hits[0] if hits else None
    if article is None and structure.get("relative") in {"previous_number", "next_number", "previous_numbers"}:
        article = _source_article(act, ref)
    if article is None:
        return None
    if not looks_revoked(article.get("text") or "", article.get("epigrafe"), str(article.get("state") or "")):
        return None
    number = str(article.get("number") or "")
    suffix = article.get("suffix")
    return _make(
        act,
        ref,
        target_id=target_id,
        eid=article.get("eId"),
        quote=_raw(ref),
        taxonomy=TaxonomyClass.amending_formula if _amending(act, ref) else TaxonomyClass.repealed_placeholder,
        reference_status=ReferenceStatus.repealed,
        group_key=f"{target_id}|eid:{article.get('eId')}",
        source=_source_text(act, ref),
        target_text=article.get("text") or article.get("epigrafe") or "(Revogado.)",
        absence=None,
        relations=_related(relations, target_id, number),
        release_sha=release_sha,
        summary=(
            f"Citation points at artigo {number}{('-' + suffix) if suffix else ''}.º, "
            "which the consolidation marks revoked. Candidate only, not a reviewed verdict."
        ),
    )


def _structure_holes(act, ref, structure, selectors, target_id, by_key, relations, release_sha):
    body = structure.get("numbering_body")
    rows = []
    for selector in selectors:
        number = selector.get("article")
        if not number:
            continue
        suffix = _longer_suffix(act, ref, str(number), selector.get("suffix"))
        hits = _locate(by_key, body, str(number), suffix)
        if not hits:
            continue
        article = hits[0]
        end = selector.get("article_end")
        if end:
            end_number, end_suffix = _split_end(str(end))
            if not _locate(by_key, article.get("body_id"), end_number, end_suffix):
                rows.append(
                    _hole(
                        act, ref, target_id, article, f"artigo {end}", "missing",
                        _absence(act, article.get("body_id"), end_number, end_suffix, by_key),
                        relations, release_sha,
                    )
                )
        wanted_number = selector.get("number")
        if wanted_number and article.get("numbers_split"):
            have = numbers_present(article)
            if str(wanted_number) not in have:
                rows.append(
                    _hole(
                        act, ref, target_id, article, f"n.º {wanted_number}", "missing",
                        f"Artigo {number}.º splits n.ºs {', '.join(sorted(have, key=int)) or '—'}; "
                        f"n.º {wanted_number} is not among them.",
                        relations, release_sha,
                    )
                )
        letter = selector.get("alinea")
        if letter:
            text = _number_text(article, selector.get("number"))
            marks = {item.lower() for item in _LINE.findall(text or "")}
            if marks and letter.lower() not in marks:
                rows.append(
                    _hole(
                        act, ref, target_id, article, f"alínea {letter})", "missing",
                        f"The line list has {', '.join(sorted(marks))}; alínea {letter}) is absent.",
                        relations, release_sha,
                    )
                )
    return rows


def _hole(act, ref, target_id, article, label, kind, proof, relations, release_sha):
    return _make(
        act,
        ref,
        target_id=target_id,
        eid=article.get("eId"),
        quote=_raw(ref),
        taxonomy=_missing_class(act, ref, relations, ""),
        reference_status=ReferenceStatus.missing,
        group_key=f"{target_id}|eid:{article.get('eId')}|{label}",
        source=_source_text(act, ref),
        target_text=article.get("text"),
        absence=proof,
        relations=_related(relations, target_id, str(article.get("number") or "")),
        release_sha=release_sha,
        summary=f"Suspected missing {label} inside an in-corpus act. Candidate only, not a reviewed verdict.",
    )


def _make(
    act, ref, *, target_id, eid, quote, taxonomy, reference_status, group_key,
    source, target_text, absence, relations, release_sha, summary,
) -> AuditFinding:
    start = _field(ref, "start")
    end = _field(ref, "end")
    return AuditFinding(
        id=finding_id(
            "broken_reference",
            str(act.get("canonical_id") or ""),
            str(_field(ref, "source_eId") or ""),
            f"{start}:{end}",
            group_key,
        ),
        detector="broken_reference",
        status=FindingStatus.candidate,
        canonical_id=str(act.get("canonical_id")),
        eId=str(_field(ref, "source_eId") or "") or eid,
        quote=quote,
        span_start=start,
        span_end=end,
        taxonomy_class=taxonomy,
        reference_status=reference_status,
        group_key=group_key,
        evidence=evidence(
            quote=quote,
            source_text=source,
            target_text=target_text,
            absence_proof=absence,
            relations=relations,
            dre_url=str(act.get("source_url") or ""),
            span_start=start,
            span_end=end,
        ),
        corpus_release_sha256=release_sha,
        disclaimer=DISCLAIMER,
    )


def _locate(by_key, body, number, suffix):
    if body:
        return list(by_key.get((body, str(number), suffix), []))
    found = []
    for (body_id, num, suf), rows in by_key.items():
        if num == str(number) and suf == suffix:
            found.extend(rows)
    return found


def _split_end(label: str) -> tuple[str, str | None]:
    if "-" in label:
        number, suffix = label.split("-", 1)
        return number, suffix or None
    return label, None


def _number_text(article: dict, number: str | None) -> str:
    if number and article.get("numbers_split"):
        for item in article.get("numbers") or []:
            if str(item.get("number")) == str(number):
                return str(item.get("text") or "")
    return str(article.get("text") or "")


def _absence(act, body, number, suffix, by_key: dict | None = None) -> str:
    if by_key:
        numbers = sorted(
            {num for (body_id, num, _suffix) in by_key if (not body or body_id == body) and str(num).isdigit()},
            key=int,
        )
    else:
        numbers = sorted(
            {
                str(article.get("number"))
                for article in act.get("articles") or []
                if (not body or article.get("body_id") == body) and str(article.get("number") or "").isdigit()
            },
            key=int,
        )
    shown = ", ".join(numbers[:40])
    extra = "" if len(numbers) <= 40 else ", …"
    suffix_bit = f"-{suffix}" if suffix else ""
    where = f"body {body}" if body else "the act"
    return (
        f"No artigo {number}{suffix_bit}.º in {where}. "
        f"Article numbers present: {shown}{extra}. "
        "A revoked placeholder would still be stored, so this number is absent rather than marked (Revogado.)."
    )


def _related(relations: list[dict], target_id: str, number: str) -> list[dict]:
    rows = []
    for row in relations:
        if row.get("target_canonical_id") not in {target_id, None, ""}:
            continue
        label = str(row.get("affected_label") or "")
        if number and number not in label and label not in {"", "diploma"}:
            continue
        rows.append(row)
        if len(rows) == 5:
            break
    return rows


def _source_text(act, ref) -> str:
    eid = str(_field(ref, "source_eId") or "")
    for article in act.get("articles") or []:
        if article.get("eId") == eid:
            return str(article.get("text") or "")
        for number in article.get("numbers") or []:
            if number.get("eId") == eid:
                return str(number.get("text") or "")
    return _raw(ref)


def _source_article(act, ref):
    eid = str(_field(ref, "source_eId") or "")
    for article in act.get("articles") or []:
        if article.get("eId") == eid or any(number.get("eId") == eid for number in article.get("numbers") or []):
            return article
    return None


def _target_id(act, structure) -> str:
    label = str(structure.get("target_act") or "")
    if label == "this":
        return str(act.get("canonical_id"))
    return label


def _structure(ref) -> dict | None:
    if isinstance(ref, dict):
        return ref.get("structure")
    structure = ref.structure
    if structure is None:
        return None
    return structure.model_dump(mode="json")


def _status(ref) -> str | None:
    if isinstance(ref, dict):
        return ref.get("status")
    status = ref.status
    return status.value if status is not None else None


def _raw(ref) -> str:
    if isinstance(ref, dict):
        return str(ref.get("raw") or "")
    return str(ref.raw or "")


def _field(ref, name):
    if isinstance(ref, dict):
        return ref.get(name)
    return getattr(ref, name, None)


def _unit_text(act, ref) -> str:
    eid = str(_field(ref, "source_eId") or "")
    if not eid:
        return ""
    for article in act.get("articles") or []:
        texts = [(article.get("eId"), article.get("text") or "")]
        texts += [(item.get("eId"), item.get("text") or "") for item in article.get("numbers") or []]
        for unit_eid, text in texts:
            if unit_eid == eid:
                return text
    return ""


def _following_text(act, ref) -> str:
    end = _field(ref, "end")
    if end is None:
        return ""
    return _unit_text(act, ref)[int(end) : int(end) + 320]


def _prefix_text(act, ref) -> str:
    start = _field(ref, "start")
    if start is None:
        return ""
    text = _unit_text(act, ref)
    return text[max(0, int(start) - 400) : int(start)]


def _amending(act, ref) -> bool:
    return amending_sentence(_prefix_text(act, ref), _following_text(act, ref))


def _missing_class(act, ref, relations, number: str) -> TaxonomyClass:
    if _amending(act, ref):
        return TaxonomyClass.amending_formula
    if number and _relation_names(relations, number):
        return TaxonomyClass.consolidation_slip
    return TaxonomyClass.enacted_reference_defect_candidate


def _relations_for(act, relations, relation_index, target_id: str) -> list[dict]:
    if relation_index is not None:
        return list(relation_index.get(target_id) or [])
    if target_id == str(act.get("canonical_id") or ""):
        return relations
    return []


def _relation_names(relations: list[dict], number: str) -> bool:
    """True when an amendment relation names this article, including inside a range.

    A missing article that those relations still name is a DRE consolidation gap
    (``consolidation_slip``), not an enacted-reference candidate.
    """
    if not number.isdigit():
        return False
    pattern = re.compile(rf"(?<!\d){number}(?!\d)")
    wanted = int(number)
    for row in relations:
        if str(row.get("type") or "") not in {"amends", "rectifies", "amendment_note", "republishes"}:
            continue
        label = str(row.get("affected_label") or "")
        if pattern.search(label):
            return True
        for start, end in re.findall(r"(\d+)\s*(?:\.º)?\s*(?:a|–|—|-)\s*(\d+)", label):
            if int(start) <= wanted <= int(end):
                return True
    return False


_LONG_SUFFIX = re.compile(r"(?<!\d)(\d+)\s*\.º\s*-\s*([A-Z]{2,})", re.IGNORECASE)


def _longer_suffix(act, ref, number: str, suffix: str | None) -> str | None:
    """The parser keeps one letter of ``138.º-AA``. The text has the rest.

    The stored span often ends on the first letter, so the next letters are read
    from the article, not from ``ref.raw``. A check against ``138.º-A`` is the wrong article.
    """
    if not number:
        return suffix
    raw = _raw(ref)
    for match in _LONG_SUFFIX.finditer(raw or ""):
        if match.group(1) == str(number):
            return match.group(2).upper()
    end = _field(ref, "end")
    unit = _unit_text(act, ref)
    if suffix and end is not None and unit:
        extra = re.match(r"([A-Za-z]{1,4})", unit[int(end) : int(end) + 6])
        if extra:
            return f"{suffix}{extra.group(1)}".upper()
    return suffix


def _beyond_act(act, selectors) -> bool:
    """True when the citation is not a self-citation of this act's own numbers.

    Every cited number past the last stored article is outside. A list that also
    names a far number (``artigos 416.º a 418.º e 1410.º``, the Civil Code, with
    the code unnamed) is outside too: the spread is the other statute.
    """
    stored = [
        int(article["number"])
        for article in act.get("articles") or []
        if str(article.get("number") or "").isdigit()
    ]
    cited = [int(item["article"]) for item in selectors if str(item.get("article") or "").isdigit()]
    if not stored or not cited:
        return False
    last = max(stored)
    if min(cited) > last + 10:
        return True
    return max(cited) - min(cited) > 200 and max(cited) > last + 10


def _body_title(act, ref) -> str:
    eid = str(_field(ref, "source_eId") or "")
    body_id = None
    for article in act.get("articles") or []:
        if article.get("eId") == eid or any(item.get("eId") == eid for item in article.get("numbers") or []):
            body_id = article.get("body_id")
            break
    if not body_id:
        return ""
    for body in act.get("numbering_bodies") or []:
        if str(body.get("id") or "") == str(body_id):
            return str(body.get("title") or "")
    return ""


def _citing_repealed(act, ref) -> bool:
    """A repealed citing unit does not produce a broken-reference candidate."""
    if _field(ref, "source_repealed"):
        return True
    eid = str(_field(ref, "source_eId") or "")
    if not eid:
        return False
    for article in act.get("articles") or []:
        if article.get("eId") == eid or any(item.get("eId") == eid for item in article.get("numbers") or []):
            return str(article.get("state") or "") in {"repealed", "suspended"}
    return False
