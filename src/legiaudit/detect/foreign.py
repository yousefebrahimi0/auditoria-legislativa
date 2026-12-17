"""A citation that names another statute must not be checked against the citing act.

Abbreviations, an act named before the articles (an aditamento), an act that
closes a list, and a regime or estatutos are resolved to a corpus act when
that act is unique. Otherwise the citation stays unverifiable and produces
no finding.
"""

from __future__ import annotations

import re

from legiaudit.citations.abbreviations import AbbreviationIndex
from legiaudit.citations.bodies import following_is_anaphora
from legiaudit.citations.extract import (
    _ACT_ONE,
    _act_label,
    _after_de,
    _code_label,
    _names_another_act,
    fold,
)

SKIP = "skip"

_AMENDING = re.compile(
    r"seguinte redac|"
    r"\b(?:e|sao|fica|ficam|foi|foram)\s+aditad|"
    r"\baditamento\b|"
    r"\b(?:sao|e|fica|ficam)\s+revogad|"
    r"\bpassa a ser revogad"
)
_BEFORE_CUE = re.compile(r"aditad|aditamento|seguinte redac")
_REGIME = re.compile(
    r"\b(?:lei do orcamento(?: do estado)?|lei geral(?: do trabalho| tributaria)?|"
    r"regime geral\b|regime juridico\b|dos estatutos\b|do regulamento referido\b|"
    r"\bestatutos\b)"
)
_TITLE_PHRASE = re.compile(
    r"((?:Lei|Regime|Estatuto|Estatutos|Regulamento|Codigo|Código)\s+"
    r"(?:d[eoa]s?\s+)?[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç-]*"
    r"(?:\s+(?:d[eoa]s?|[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç-]*)){0,8})"
)


def amending_sentence(prefix: str, following: str) -> bool:
    """The citation sits in an amending, aditamento or repeal formula."""
    window = fold(f"{prefix[-240:]} {following[:220]}")
    return _AMENDING.search(window) is not None


def foreign_act(
    *,
    citing_id: str,
    target: str,
    span: str,
    prefix: str,
    following: str,
    index,
    abbreviations: AbbreviationIndex | None,
    catalogue: dict,
) -> str | None:
    """Canonical id to check instead, ``skip``, or None to keep the citing act.

    ``skip`` means the sentence names another statute and this corpus cannot
    attach one act. No finding is emitted.
    """
    if target not in {"", "this", citing_id}:
        return None
    if following_is_anaphora(following):
        return SKIP

    sigla_at = _immediate_sigla(span, following, abbreviations)
    if sigla_at is not None:
        return sigla_at

    if _names_another_act(following):
        return _from_following(following, index, citing_id, catalogue)

    later = _act_after_list(following)
    if later is not None:
        return _from_act_match(later, index, citing_id, catalogue)

    earlier = _act_named_before(prefix)
    if earlier is not None:
        return _from_act_match(earlier, index, citing_id, catalogue)

    if _REGIME.search(fold(f"{span} {following[:180]}")):
        named = _title_target(f"{span} {following[:180]}", index, citing_id, catalogue)
        return named if named is not None else SKIP
    return None


def _immediate_sigla(span: str, following: str, abbreviations: AbbreviationIndex | None) -> str | None:
    """A sigla is the target only when it is the statute named by this citation.

    A later sigla in the same sentence (``do Código Civil ... do RJUE``) is not it.
    """
    pieces = []
    tail = re.search(r"d[oa]s?\s+([A-ZÁÉÍÓÚ]{2,8})\s*$", span or "")
    if tail:
        pieces.append(tail.group(1))
    rest = _after_de(following)
    if rest:
        head = re.match(r"([A-ZÁÉÍÓÚ]{2,8})\b", rest)
        if head:
            pieces.append(head.group(1))
    if not pieces:
        return None
    sigla = pieces[0]
    if abbreviations is None:
        from legiaudit.citations.abbreviations import CURATED

        return SKIP if sigla in CURATED else None
    if sigla not in abbreviations.known:
        return None
    canonical = abbreviations.resolved.get(sigla)
    if canonical:
        return canonical
    return SKIP


def _from_following(following: str, index, citing_id: str, catalogue: dict) -> str | None:
    rest = _after_de(following)
    if rest is None or index is None:
        return SKIP
    act_match = _ACT_ONE.match(rest)
    if act_match is not None and act_match.start() == 0:
        return _from_act_match(act_match, index, citing_id, catalogue)
    return _title_target(rest, index, citing_id, catalogue) or SKIP


def _from_act_match(match, index, citing_id: str, catalogue: dict) -> str | None:
    if index is None:
        return SKIP
    label, _body = _act_label(match.group("word"), match.group("num"), index, citing_id)
    return _accept(label, citing_id, catalogue)


def _title_target(text: str, index, citing_id: str, catalogue: dict) -> str | None:
    if index is None:
        return None
    match = _TITLE_PHRASE.search(text or "")
    if match is None:
        return None
    label, _body = _code_label(match.group(1), index, citing_id, "")
    accepted = _accept(label, citing_id, catalogue)
    if accepted is not None:
        return accepted
    # A regime title that is not a Código still counts as named and unresolved.
    return None


def _accept(label: str, citing_id: str, catalogue: dict) -> str | None:
    if label in {"this", citing_id}:
        return None
    if str(label).startswith("eli/") and (not catalogue or label in catalogue):
        return label
    if label in {"ambiguous"} or str(label).startswith(("external:", "named:")):
        return SKIP
    return SKIP


def _act_after_list(following: str):
    """An act that closes the sentence after a list, not the word immediately after ``do``."""
    sentence = re.split(r"\.\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ«])", following or "", maxsplit=1)[0][:320]
    if not sentence:
        return None
    match = _ACT_ONE.search(sentence)
    if match is None:
        return None
    before = fold(sentence[: match.start()])
    if "todos d" in before or "todas d" in before:
        return match
    if re.search(r"\bartigo\b|\bn\.|\balinea\b", before) and match.start() > 12:
        return match
    return None


def _act_named_before(prefix: str):
    if not prefix or _BEFORE_CUE.search(fold(prefix[-400:])) is None:
        return None
    found = list(_ACT_ONE.finditer(prefix[-400:]))
    if not found:
        return None
    return found[-1]
