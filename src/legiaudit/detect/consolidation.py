"""Consolidation against machine-checkable amendments, rectifications and republications.

A check runs only when the amending text states the operation and a relation
names the same article. Wording is compared after accents and spacing are
folded. A quote that is only ``[...]`` is not checkable. A republication is
flagged when its publication date is later than the consolidation date.
"""

from __future__ import annotations

import re

from legiaudit.citations.extract import fold
from legiaudit.detect.common import DISCLAIMER, evidence, finding_id
from legiaudit.detect.numbering_rules import looks_revoked
from legiaudit.model.types import AuditFinding, FindingStatus, TaxonomyClass

_PASSA = re.compile(
    r"passa(?:m)? a ter a seguinte reda[cç][aã]o\s*:?\s*«([^»]{20,})»",
    re.IGNORECASE | re.DOTALL,
)
# A heading is ``Artigo N.º`` at the start of the quote, after a line break, or
# glued to the previous sentence (``.Artigo 13.º``). A lowercase ``artigo 8.º``
# inside the rule is a citation, not the next heading.
_QUOTE_HEAD = re.compile(
    r"(?:(?<=\A)|(?<=\n)|(?<=[.;:]))\s*(?:Artigo|ARTIGO)\s+(\d+)\s*\.\s*º(?:\s*-\s*([A-Za-z]+))?",
)
_BARE_LABEL = re.compile(r"^(\d+)(?:\s*\.º)?(?:\s*-\s*([A-Za-z]+))?$", re.IGNORECASE)
_ADITADO = re.compile(
    r"(?:[ée]|s[aã]o)\s+aditad[oa]s?\b.{0,220}?artigos?\s+(\d+)\.º(?:\s*-\s*([A-Za-z]+))?",
    re.IGNORECASE | re.DOTALL,
)
_REVOGADO = re.compile(
    r"(?:[ée]|s[aã]o)(?:\s+ainda)?\s+revogad[oa]s?\b(.{0,400})",
    re.IGNORECASE | re.DOTALL,
)
_ART = re.compile(r"artigos?\s+(\d+)\.º(?:\s*-\s*([A-Za-z]+))?", re.IGNORECASE)
_ONDE = re.compile(
    r"onde se l[eê]\s*«([^»]{8,200})»\s*,?\s*deve(?:\s+passar\s+a)?\s+ler-se\s*«([^»]{8,200})»",
    re.IGNORECASE | re.DOTALL,
)
_WHOLE = {"", "diploma", "todo o diploma", "integralmente"}


def consolidation_findings(
    act: dict,
    outgoing: list[dict],
    incoming: list[dict],
    catalogue: dict[str, list[dict]],
    release_sha: str,
    relations_by_target: dict[str, list[dict]] | None = None,
) -> list[AuditFinding]:
    rows: list[AuditFinding] = []
    rows.extend(_republication(act, incoming, release_sha))
    text = _act_text(act)
    if text.strip():
        rows.extend(_wording(act, text, outgoing, catalogue, release_sha, relations_by_target or {}))
        rows.extend(_added(act, text, outgoing, catalogue, release_sha))
        rows.extend(_repealed_present(act, text, outgoing, catalogue, release_sha))
        rows.extend(_rectification(act, text, outgoing, catalogue, release_sha))
    return rows


def _wording(act, text, outgoing, catalogue, release_sha, relations_by_target) -> list[AuditFinding]:
    rows = []
    source_date = act.get("publication_date")
    for match in _PASSA.finditer(text):
        for number, suffix, body in _quoted_articles(match.group(1)):
            sentence = _strip_marker(_substantive(body) or "")
            if _substantive(sentence) is None:
                continue
            target = _one_target(outgoing, number, suffix, {"amends", "republishes"})
            if target is None:
                continue
            if _later_amendment(relations_by_target, target, number, suffix, source_date):
                continue
            hits = _hits(catalogue, target, number, suffix)
            folded = fold(sentence)
            if not hits:
                rows.append(
                    _make(
                        act, number, suffix, target, TaxonomyClass.consolidation_wording,
                        quote=sentence[:300],
                        proof=(
                            f"The amending text gives artigo { _label(number, suffix) } a new wording, "
                            "and the consolidated act does not store that article."
                        ),
                        release_sha=release_sha,
                        source=match.group(0),
                    )
                )
                continue
            if any(item.get("norm_truncated") for item in hits):
                continue
            if any(folded in str(item.get("norm") or "") for item in hits):
                continue
            rows.append(
                _make(
                    act, number, suffix, target, TaxonomyClass.consolidation_wording,
                    quote=sentence[:300],
                    proof=(
                        "The quoted new wording is not in the consolidated article. "
                        "Comparison is on folded text, accents and spacing removed."
                    ),
                    release_sha=release_sha,
                    source=match.group(0),
                    target_text=str(hits[0].get("norm") or "")[:500],
                )
            )
    return rows


def _quoted_articles(quote: str) -> list[tuple[str, str | None, str]]:
    """Each amended article, and only the text under its own ``Artigo N.º`` heading.

    The body stops at the next ``Artigo`` heading or at the end of the quote
    (the closing guillemet is already outside ``quote``). Text that belongs to
    another heading is never returned for this article. A number mentioned only
    before ``passa a ter`` is not used.
    """
    heads = list(_QUOTE_HEAD.finditer(quote))
    rows = []
    for index, head in enumerate(heads):
        end = heads[index + 1].start() if index + 1 < len(heads) else len(quote)
        body = quote[head.end() : end]
        # A heading the pattern missed still ends this article's text.
        cut = re.search(r"(?:Artigo|ARTIGO)\s+\d+\s*\.\s*º", body)
        if cut is not None:
            body = body[: cut.start()]
        rows.append((head.group(1), _suf(head.group(2)), body))
    return rows


def _added(act, text, outgoing, catalogue, release_sha) -> list[AuditFinding]:
    rows = []
    for match in _ADITADO.finditer(text):
        number, suffix = match.group(1), _suf(match.group(2))
        target = _one_target(outgoing, number, suffix, {"amends"})
        if target is None:
            continue
        if _hits(catalogue, target, number, suffix):
            continue
        rows.append(
            _make(
                act, number, suffix, target, TaxonomyClass.consolidation_added_absent,
                quote=match.group(0)[:300],
                proof=(
                    f"The amending text says artigo { _label(number, suffix) } is added, "
                    "and the consolidated act does not store it."
                ),
                release_sha=release_sha,
                source=match.group(0),
            )
        )
    return rows


def _repealed_present(act, text, outgoing, catalogue, release_sha) -> list[AuditFinding]:
    rows = []
    for match in _REVOGADO.finditer(text):
        window = match.group(1)
        if "artigo" not in window.lower():
            continue
        clause = re.split(r"\.\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ«]", window, maxsplit=1)[0]
        for article in _ART.finditer(clause):
            number, suffix = article.group(1), _suf(article.group(2))
            if not _whole_article(clause, article.start()):
                continue
            target = _one_target(outgoing, number, suffix, {"repeals", "amends"})
            if target is None:
                continue
            hits = [
                item for item in _hits(catalogue, target, number, suffix)
                if str(item.get("state") or "") == "in_force"
                and not looks_revoked(str(item.get("norm") or ""), item.get("epigrafe"), "in_force")
            ]
            if not hits:
                continue
            rows.append(
                _make(
                    act, number, suffix, target, TaxonomyClass.consolidation_repeal_present,
                    quote=match.group(0)[:300],
                    proof=(
                        f"The amending text revokes artigo { _label(number, suffix) }. "
                        "The consolidated article is still marked in force and is not a (Revogado.) placeholder."
                    ),
                    release_sha=release_sha,
                    source=match.group(0),
                )
            )
    return rows


def _rectification(act, text, outgoing, catalogue, release_sha) -> list[AuditFinding]:
    rows = []
    rectifies = [row for row in outgoing if str(row.get("type") or "") == "rectifies"]
    if not rectifies:
        return []
    for match in _ONDE.finditer(text):
        old, new = match.group(1), match.group(2)
        old_folded, new_folded = fold(old), fold(new)
        if len(old_folded) < 12 or old_folded == new_folded:
            continue
        targets = []
        for row in rectifies:
            target = str(row.get("target_canonical_id") or "")
            if target:
                targets.append((target, row))
        unique = {item[0] for item in targets}
        if len(unique) != 1:
            continue
        target = next(iter(unique))
        number = _number_from_label(str(targets[0][1].get("affected_label") or ""))
        hits = _hits(catalogue, target, number, None) if number else list(catalogue.get(target) or [])
        if not hits or any(item.get("norm_truncated") for item in hits):
            continue
        applied = [
            item for item in hits
            if old_folded in str(item.get("norm") or "") and new_folded not in str(item.get("norm") or "")
        ]
        if applied:
            rows.append(
                _make(
                    act, number or "?", None, target, TaxonomyClass.rectification_not_applied,
                    quote=match.group(0)[:300],
                    proof=(
                        "The rectification says to replace a wording that the consolidated text still has, "
                        "and the replacement is not in that text."
                    ),
                    release_sha=release_sha,
                    source=match.group(0),
                )
            )
    return rows


def _republication(act, incoming, release_sha) -> list[AuditFinding]:
    consolidation = _date(act.get("consolidation_date"))
    if consolidation is None:
        return []
    latest = None
    for row in incoming:
        if str(row.get("type") or "") != "republishes":
            continue
        published = _date(row.get("publication_date"))
        if published is None:
            continue
        if latest is None or published > latest[0]:
            latest = (published, row)
    if latest is None or latest[0] <= consolidation:
        return []
    published, row = latest
    quote = f"Republicação de {published.isoformat()} posterior à consolidação de {consolidation.isoformat()}."
    return [
        AuditFinding(
            id=finding_id(
                "consolidation",
                str(act.get("canonical_id") or ""),
                "",
                "republication",
                published.isoformat(),
            ),
            detector="consolidation",
            status=FindingStatus.candidate,
            canonical_id=str(act.get("canonical_id")),
            eId=None,
            quote=quote,
            taxonomy_class=TaxonomyClass.republication_newer,
            group_key=f"{act.get('canonical_id')}|republication|{published.isoformat()}",
            evidence=evidence(
                quote=quote,
                source_text=str(row.get("source_label") or ""),
                dre_url=str(act.get("source_url") or ""),
                absence_proof=(
                    f"Relation {row.get('id')} republishes this act on {published.isoformat()}. "
                    f"The stored consolidation date is {consolidation.isoformat()}."
                ),
                relations=[row],
            ),
            corpus_release_sha256=release_sha,
            disclaimer=DISCLAIMER,
        )
    ]


def _one_target(outgoing, number: str, suffix: str | None, types: set[str]) -> str | None:
    found = []
    for row in outgoing:
        if str(row.get("type") or "") not in types:
            continue
        label = str(row.get("affected_label") or "")
        if not _label_names(label, number, suffix):
            continue
        target = str(row.get("target_canonical_id") or "")
        if target:
            found.append(target)
    unique = list(dict.fromkeys(found))
    if len(unique) != 1:
        return None
    return unique[0]


def _label_names(label: str, number: str, suffix: str | None) -> bool:
    if fold(label) in _WHOLE:
        return False
    bare = _BARE_LABEL.fullmatch(label.strip())
    if bare is not None:
        return bare.group(1) == str(number) and (suffix or None) == _suf(bare.group(2))
    for match in _ART.finditer(label):
        if match.group(1) != str(number):
            continue
        label_suffix = _suf(match.group(2))
        if (suffix or None) != (label_suffix or None):
            continue
        return True
    return False


def _hits(catalogue, target, number, suffix):
    rows = []
    for item in catalogue.get(target) or []:
        if str(item.get("number")) != str(number):
            continue
        item_suffix = str(item.get("suffix") or "").upper()
        if suffix:
            if item_suffix != suffix:
                continue
        elif item_suffix:
            continue
        rows.append(item)
    return rows


def _later_amendment(by_target, target, number, suffix, source_date) -> bool:
    """A later amendment of the same article means this wording is not the one in force."""
    source = _date(source_date)
    if source is None:
        return False
    for row in by_target.get(target) or []:
        if str(row.get("type") or "") not in {"amends", "republishes"}:
            continue
        if not _label_names(str(row.get("affected_label") or ""), number, suffix):
            continue
        published = _date(row.get("publication_date"))
        if published is not None and published > source:
            return True
    return False


def _whole_article(clause: str, at: int) -> bool:
    """A repeal of a n.º or an alínea does not remove the article."""
    before = clause[max(0, at - 48) : at]
    return re.search(r"n\.ºs?|n\.os|al[ií]neas?", before, re.IGNORECASE) is None


def _strip_marker(sentence: str) -> str:
    return re.sub(r"^(?:\d+\s*[-–.—]\s*)+", "", sentence or "").strip()


def _substantive(quote: str) -> str | None:
    cleaned = quote.replace("[...]", " ").replace("[…]", " ")
    best = ""
    for part in re.split(r"[.\n;]", cleaned):
        words = re.findall(r"[A-Za-zÀ-ÿ]{3,}", part)
        if len(words) >= 5 and len(part.strip()) > len(best):
            best = part.strip()
    return best or None


def _act_text(act) -> str:
    chunks = []
    for article in act.get("articles") or []:
        chunks.append(str(article.get("text") or ""))
    return "\n".join(chunks)


def _suf(raw: str | None) -> str | None:
    if not raw:
        return None
    return raw.upper()


def _label(number: str, suffix: str | None) -> str:
    return f"{number}.º-{suffix}" if suffix else f"{number}.º"


def _number_from_label(label: str) -> str | None:
    bare = _BARE_LABEL.fullmatch(label.strip())
    if bare is not None:
        return bare.group(1)
    match = _ART.search(label)
    if match is None:
        return None
    return match.group(1)


def _date(raw):
    from datetime import date

    if isinstance(raw, date):
        return raw
    if isinstance(raw, str) and len(raw) >= 10:
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None
    return None


def _make(act, number, suffix, target, taxonomy, *, quote, proof, release_sha, source, target_text=None):
    group = f"{target}|art:{number}|suf:{suffix or ''}|{taxonomy.value}"
    return AuditFinding(
        id=finding_id("consolidation", str(act.get("canonical_id") or ""), "", group, target),
        detector="consolidation",
        status=FindingStatus.candidate,
        canonical_id=str(act.get("canonical_id")),
        eId=None,
        quote=quote,
        taxonomy_class=taxonomy,
        group_key=group,
        evidence=evidence(
            quote=quote,
            source_text=source,
            target_text=target_text,
            dre_url=str(act.get("source_url") or ""),
            absence_proof=proof,
        ),
        corpus_release_sha256=release_sha,
        disclaimer=DISCLAIMER,
    )
