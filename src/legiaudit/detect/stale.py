"""Stale candidates: extinct bodies, escudos or contos, and repealed acts.

The extinct-body list is ``config/extinct_entities.yml``. Every name on it was
taken from an extinction or dissolution formula in this corpus, with the source
act recorded there. Names are not invented.

A citation of an act that a whole-diploma repeal relation marks as repealed is
``stale_reference`` only when the broken-reference detector did not already
emit a finding for that same span.
"""

from __future__ import annotations

import re
from functools import lru_cache

import yaml

from legiaudit.detect.common import DISCLAIMER, evidence, finding_id
from legiaudit.detect.foreign import _inserted
from legiaudit.model.types import AuditFinding, FindingStatus, ReferenceStatus, TaxonomyClass
from legiaudit.paths import repo_root

_CURRENCY = re.compile(
    r"(?<![\w])(\d[\d\s.\u00a0]{0,16})\s*(escudos?|contos?)\b",
    re.IGNORECASE,
)
_NEAR_EXTINCTION = re.compile(
    r"extint|dissolvid|extinto|extinta|antiga?\b|suceder",
    re.IGNORECASE,
)
# An empty affected_label is a missing article pointer, not a whole-diploma repeal.
_WHOLE = {"diploma", "todo o diploma", "integralmente"}
_HISTORICAL = re.compile(
    r"revogad|revoga\b|reda[cç][aã]o|redac[cç]|alterad|altera[cç][aãõ]o|altera[cç][oõ]es|"
    r"aditad|retific|aprovad[oa]\s+(?:pel[oa]|em\s+anexo)|na\s+reda[cç][aã]o\s+dada\s+por|"
    r"republicad|criad[oa]s?\s+pel[oa]|refer[eê]ncias?\s+feitas|passam a ser feitas",
    re.IGNORECASE,
)
_AMENDING_EPIGRAPH = re.compile(
    r"^\s*(?:altera[cç][aã]o|aditamento|republica)",
    re.IGNORECASE,
)
_AMENDING_SENTENCE = re.compile(
    r"passa(?:m)? a ter a seguinte reda|refer[eê]ncias?\s+feitas",
    re.IGNORECASE,
)
_REPEAL_LIST = re.compile(
    r"s[aã]o\s+revogad|consideram-se\s+revogad|n[aã]o\s+vig[eê]ncia|ficam revogad",
    re.IGNORECASE,
)
_SAVING = re.compile(
    r"sem preju[ií]zo|n[aã]o prejudica|mant[eê]m-se em vigor|"
    r"aplic[aá]vel aos processos pendentes|continuam a reger-se",
    re.IGNORECASE,
)
_SKIP_STATUS = {"historical", "eu", "ambiguous", "external_named", "not_ingested"}


def stale_findings(
    act: dict,
    refs: list,
    broken_spans: set[tuple],
    repealed_acts: set[str],
    release_sha: str,
) -> list[AuditFinding]:
    rows: list[AuditFinding] = []
    entities = _entities()
    citing = str(act.get("canonical_id") or "")
    for article in act.get("articles") or []:
        if str(article.get("state") or "") != "in_force":
            continue
        text = str(article.get("text") or "")
        for match in _CURRENCY.finditer(text):
            # Quoted amending text is the other act's rule, the Phase 4a.2 inserted-text rule.
            # A repeal list names the repealed diploma, not this act's operative amount.
            if _inserted(text, match.start(), match.end(), str(article.get("body_title") or "")):
                continue
            if _REPEAL_LIST.search(text[: match.end()]):
                continue
            rows.append(
                _make(
                    act,
                    article.get("eId"),
                    TaxonomyClass.obsolete_currency,
                    match.group(0).strip(),
                    text,
                    (
                        "Operative text of an in-force article still names escudos or contos. "
                        "The euro replaced the escudo. A historical recital in a preamble is not an article."
                    ),
                    f"{citing}|{article.get('eId')}|currency|{match.start()}",
                    release_sha,
                )
            )
            break
        for entity in entities:
            if citing == entity["source"]:
                continue
            name = entity["name"]
            found = _find_name(text, name)
            if found is None:
                continue
            window = text[max(0, found - 80) : found + len(name) + 80]
            if _NEAR_EXTINCTION.search(window):
                continue
            rows.append(
                _make(
                    act,
                    article.get("eId"),
                    TaxonomyClass.extinct_body,
                    name,
                    text,
                    (
                        f"{name} is named in an in-force article. "
                        f"The corpus extinction act is {entity['source']}: {entity['evidence']}"
                    ),
                    f"{citing}|{article.get('eId')}|extinct|{_slug(name)}",
                    release_sha,
                )
            )
    rows.extend(_stale_references(act, refs, broken_spans, repealed_acts, release_sha))
    return rows


def repealed_act_ids(relations_by_target: dict[str, list[dict]]) -> set[str]:
    """Acts a relation repeals as a whole diploma, not one article."""
    found = set()
    for target, rows in relations_by_target.items():
        for row in rows:
            if str(row.get("type") or "") != "repeals":
                continue
            label = re.sub(r"\s+", " ", str(row.get("affected_label") or "")).strip().lower()
            if label in _WHOLE:
                found.add(target)
    return found


def _stale_references(act, refs, broken_spans, repealed_acts, release_sha) -> list[AuditFinding]:
    rows = []
    citing = str(act.get("canonical_id") or "")
    articles = {
        str(article.get("eId") or ""): article
        for article in act.get("articles") or []
        if str(article.get("state") or "") == "in_force"
    }
    for ref in refs:
        structure = ref.get("structure") if isinstance(ref, dict) else (
            None if ref.structure is None else ref.structure.model_dump(mode="json")
        )
        if not structure:
            continue
        status = ref.get("status") if isinstance(ref, dict) else getattr(ref, "status", None)
        status_value = status.value if hasattr(status, "value") else status
        if status_value in _SKIP_STATUS:
            continue
        target = str(structure.get("target_act") or "")
        if target in {"", "this"}:
            target = citing
        if target == citing or target not in repealed_acts:
            continue
        start = ref.get("start") if isinstance(ref, dict) else ref.start
        end = ref.get("end") if isinstance(ref, dict) else ref.end
        eid = ref.get("source_eId") if isinstance(ref, dict) else ref.source_eId
        article = articles.get(str(eid or ""))
        if article is None:
            continue
        if (str(eid or ""), start, end) in broken_spans:
            continue
        raw = str((ref.get("raw") if isinstance(ref, dict) else ref.raw) or "")
        article_text = str(article.get("text") or "")
        window = _span_window(article_text, start, end, raw)
        if _HISTORICAL.search(window) or _SAVING.search(window):
            continue
        # An amendment paragraph can name the act being rewritten more than 160
        # characters before ``passa a ter a seguinte redação``. The paragraph is
        # that formula, not an operative citation. Saving stays on the short
        # window: ``Sem prejuízo do artigo 9.º`` does not save a later citation.
        paragraph = _paragraph_at(article_text, start, end, raw)
        if _AMENDING_SENTENCE.search(paragraph):
            continue
        epigraph = str(article.get("epigrafe") or "")
        if _AMENDING_EPIGRAPH.search(epigraph) and _named_in(epigraph, raw):
            continue
        rows.append(
            _make(
                act,
                eid,
                TaxonomyClass.stale_reference,
                str(raw or ""),
                str(article.get("text") or raw),
                (
                    f"{target} has a whole-diploma repeal relation. "
                    "This citation did not already produce a broken_reference finding."
                ),
                f"{act.get('canonical_id')}|{eid}|stale|{target}|{start}:{end}",
                release_sha,
                reference_status=ReferenceStatus.repealed,
            )
        )
    return rows


def _paragraph_at(text: str, start, end, raw: str) -> str:
    """The newline-bounded paragraph that holds the citation."""
    if isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(text):
        left = text.rfind("\n", 0, start) + 1
        right = text.find("\n", end)
        return text[left : len(text) if right == -1 else right]
    if raw and raw in text:
        at = text.find(raw)
        left = text.rfind("\n", 0, at) + 1
        right = text.find("\n", at + len(raw))
        return text[left : len(text) if right == -1 else right]
    return raw


def _named_in(epigraph: str, raw: str) -> bool:
    """True when the amending epigraph names the same diploma number as the citation."""
    number = re.search(r"\d+(?:-[A-Za-z])?/\d+", raw)
    if number is None:
        return False
    return number.group(0).lower() in epigraph.lower()


def _span_window(text: str, start, end, raw: str) -> str:
    """The citation and the words around it.

    The stored span is used when it falls inside the article. A search for the
    raw string is the fallback, because some spans stop before the date.
    """
    if isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(text):
        return text[max(0, start - 160) : min(len(text), end + 160)]
    if raw and raw in text:
        at = text.find(raw)
        return text[max(0, at - 160) : at + len(raw) + 160]
    return raw


def _find_name(text: str, name: str) -> int | None:
    match = re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.IGNORECASE)
    if match is None:
        return None
    return match.start()


def _make(act, eid, taxonomy, quote, source, proof, group, release_sha, reference_status=None):
    return AuditFinding(
        id=finding_id("stale", str(act.get("canonical_id") or ""), str(eid or ""), group, taxonomy.value),
        detector="stale",
        status=FindingStatus.candidate,
        canonical_id=str(act.get("canonical_id")),
        eId=None if eid is None else str(eid),
        quote=quote[:300],
        taxonomy_class=taxonomy,
        reference_status=reference_status,
        group_key=group,
        evidence=evidence(
            quote=quote[:300],
            source_text=source,
            dre_url=str(act.get("source_url") or ""),
            absence_proof=proof,
        ),
        corpus_release_sha256=release_sha,
        disclaimer=DISCLAIMER,
    )


def _slug(name: str) -> str:
    return re.sub(r"\s+", "-", name.lower())[:40]


@lru_cache(maxsize=1)
def _entities() -> tuple[dict, ...]:
    path = repo_root() / "config" / "extinct_entities.yml"
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    rows = []
    for item in payload.get("entities") or []:
        name = str(item.get("name") or "").strip()
        source = str(item.get("source_canonical_id") or "").strip()
        evidence_text = str(item.get("evidence") or "").strip()
        if name and source and evidence_text:
            rows.append({"name": name, "source": source, "evidence": evidence_text})
    return tuple(rows)
