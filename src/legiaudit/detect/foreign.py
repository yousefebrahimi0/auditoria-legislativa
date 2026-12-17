"""A citation is checked against the citing act only as a default that can be refused.

The citing act is the target only when the sentence names no outside instrument,
or the citation itself says ``do presente decreto-lei``, ``da presente lei``,
``deste diploma``, ``do presente regime`` (and the same for código and
regulamento). A named treaty, regulation, directive, sigla, constitution, code,
regime, estatuto or other act is an outside target. One corpus act is checked.
Anything else is unverifiable (``external_named``) and produces no finding.

Inserted wording is not the citing act: a republication annex, text after
``com a seguinte redação`` / ``é aditado``, and an ``Artigo N.º`` heading.
"""

from __future__ import annotations

import re

from legiaudit.citations.abbreviations import CURATED, AbbreviationIndex
from legiaudit.citations.bodies import following_is_anaphora
from legiaudit.citations.extract import (
    _ACT_ONE,
    _act_label,
    _code_label,
    _title_key,
    fold,
)

SKIP = "skip"

_AMENDING = re.compile(
    r"seguinte redac|"
    r"\b(?:e|sao|fica|ficam|foi|foram)\s+aditad|"
    r"\baditamento\b|"
    r"\b(?:sao|e|fica|ficam)(?:\s+\w+){0,3}\s+revogad|"
    r"\bpassa(?:m)? a ser revogad|"
    r"\bpassam a constituir|\bpassa a constituir"
)

# Acronyms that name an instrument even when the corpus has no such designation.
_EXTERNAL_SIGLAS = frozenset(
    {
        "TFUE",
        "TUE",
        "EMIR",
        "REACH",
        "RGPD",
        "GDPR",
        "CLP",
        "RME",
        "CIMI",
        "CNUDM",
        "OFVM",
        "RJCE",
        "RJUE",
    }
)
# Tokens that look like siglas and are not statutes.
_SIGLA_STOP = frozenset(
    {
        "DR",
        "UE",
        "CE",
        "CEE",
        "EU",
        "NIF",
        "NIPC",
        "IVA",
        "IRC",
        "IRS",
        "PO",
        "FSE",
        "RAM",
        "CAE",
        "PIB",
        "SI",
        "ONU",
        "ASF",
    }
)
_SELF_PRESENT = re.compile(
    r"\b(?:(?:"
    r"(?:do|da|deste|desta|neste|nesta)\s+presente\s+(?:decreto-lei|decreto|lei|diploma|regime|codigo|regulamento)"
    r"|deste\s+diploma|desta\s+lei|neste\s+diploma|nesta\s+lei"
    r"|do\s+presente\s+regime|da\s+presente\s+lei|do\s+presente\s+decreto-lei"
    r")\b)"
)
_HEADING_LINE = re.compile(
    r"(?m)^\s*Art(?:igo|\.)\s+\d+\.º(?:\s*-\s*[A-Z]+)?\s*(?:\.{2,3}|…)?\s*$",
    re.IGNORECASE,
)
_SIGLA_TOKEN = re.compile(r"(?<![A-Za-zÀ-ÿ])([A-ZÁÉÍÓÚ]{2,8})(?![A-Za-zÀ-ÿ])")
_GOVERNED_SIGLA = re.compile(
    r"\b(?:do|da|dos|das|no|na|ao|à|pelo|pela)\s+([A-ZÁÉÍÓÚ]{2,8})\b"
)
_ROMAN = re.compile(
    r"^(?:I{1,3}|IV|VI{0,3}|IX|X{1,3}|XI{0,3}|XIV|XV|XVI{0,3}|XIX|XX|XXX|XL|L)$"
)
_CUE = re.compile(
    r"\b(?:Constitui[cç][aã]o|C[oó]digo|Estatutos|Estatuto|Regime|Regulamento|"
    r"Tratado|Diretiva|Directiva|Lei-Quadro|Lei\s+Geral|"
    r"Lei\s+do\s+Or[cç]amento)\b",
    re.IGNORECASE,
)
# A marriage contract is not a treaty. A letter is not the Charter.
_CONVENCAO = re.compile(
    r"\bConven[cç][aã]o\s+(?:d[eoa]s?\s+|sobre\s+|internacional\b|(?![Aa]ntenup)[A-ZÁÉÍÓÚÂÊÔÃÕÇ])",
    re.IGNORECASE,
)
_CARTA = re.compile(
    r"\bCarta\s+(?:d[eoa]s?\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ]|dos\s+Direitos|Europeia|Social)\b",
    re.IGNORECASE,
)
_APPROVER = re.compile(
    r"aprovad[oa]s?\s+(?:pelo|pela|pelos|pelas|em\s+anexo\s+(?:à|ao|aos|às)|por)",
    re.IGNORECASE,
)
_LATER_AMEND = re.compile(
    r"com\s+as\s+altera[cç][oõ]es|altera[cç][oõ]es\s+introduzid|"
    r"(?:rectificad|retificad)[oa]s?\s+pel[oa]",
    re.IGNORECASE,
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
    unit: str | None = None,
    start: int | None = None,
    end: int | None = None,
    body_title: str = "",
) -> str | None:
    """Canonical id to check instead, ``skip``, or None to keep the citing act.

    ``skip`` means the sentence names an outside instrument this corpus cannot
    attach to one act, or the span is inserted text. No finding is emitted.
    That is the ``external_named`` / unverifiable outcome.
    """
    if target not in {"", "this", citing_id}:
        return None
    text, rel_start, rel_end = _placed(prefix, span, following, unit, start, end)
    if _inserted(text, rel_start, rel_end, body_title):
        return SKIP
    if following_is_anaphora(following):
        return SKIP
    if _explicit_self(text[rel_start:rel_end], text[rel_end:]):
        return None
    sentence = _sentence(text, rel_start, rel_end)
    # «daquela lei orgânica» names an earlier act. It is not this diploma.
    if _OTHER_ANAPHORA.search(fold(sentence)):
        return SKIP
    # «da Portaria» with no number is another act. A numbered portaria is resolved below.
    if _bare_portaria(sentence):
        return SKIP
    results = _instruments(sentence, index, citing_id, catalogue, abbreviations)
    if not results:
        return None
    ids: set[str] = set()
    for item in results:
        if item == "self":
            continue
        if item in {SKIP, "unresolved"}:
            return SKIP
        ids.add(item)
    if not ids:
        return None
    if len(ids) == 1:
        return next(iter(ids))
    return SKIP


def _placed(prefix, span, following, unit, start, end):
    if unit is not None and start is not None and end is not None:
        return unit, int(start), int(end)
    text = f"{prefix}{span}{following}"
    rel = len(prefix or "")
    return text, rel, rel + len(span or "")


def explicit_self_citation(span: str, following: str) -> bool:
    """The citation's own tail names this diploma (``do presente decreto-lei``, ``deste diploma``)."""
    return _explicit_self(span, following)


def _explicit_self(span: str, following: str) -> bool:
    """The citation's own tail names this diploma, not a later instrument."""
    window = f"{span} {following[:220]}"
    clause = re.split(
        r"[,;]|\s+e\s+(?:do|da|dos|das|no|na)\s+",
        window,
        maxsplit=1,
    )[0]
    return _SELF_PRESENT.search(fold(clause)) is not None


def _inserted(text: str, start: int, end: int, body_title: str) -> bool:
    """Quoted new wording, a republication annex, or an inserted article heading."""
    if "republic" in fold(body_title or ""):
        return True
    opened = text.rfind("«", 0, start)
    if opened != -1 and text.find("»", opened, start) == -1 and "»" in text[end:]:
        return True
    prefix = fold(text[:start])
    # ``redacção seguinte`` is the same cue as ``seguinte redação``.
    if "seguinte redac" in prefix or "redacao seguinte" in prefix or re.search(r"\b(?:e|sao)\s+aditad", prefix):
        return True
    if _heading_at(text, start, end):
        return True
    return _HEADING_LINE.search(text[:start]) is not None


def _heading_at(text: str, start: int, end: int) -> bool:
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end].strip().strip("«»")
    return _HEADING_LINE.fullmatch(line) is not None


def _sentence(text: str, start: int, end: int) -> str:
    """The sentence around the citation. A list's commas stay inside it."""
    head = text[:start]
    boundary = 0
    for match in re.finditer(r"(?<=\.)\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ«])", head):
        boundary = match.end()
    # A heading line is another sentence, so it does not donate its name backwards.
    heading = None
    for match in _HEADING_LINE.finditer(head):
        heading = match.end()
    if heading is not None and heading >= boundary:
        boundary = heading
    tail = text[end:]
    stop = len(text)
    match = re.search(r"(?<=\.)\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ«])", tail)
    if match:
        stop = end + match.start()
    return text[boundary:stop]


def _instruments(sentence: str, index, citing_id: str, catalogue: dict, abbreviations) -> list[str]:
    found: list[str] = []
    found.extend(_act_instruments(sentence, index, citing_id, catalogue))
    found.extend(_title_instruments(sentence, index, citing_id, catalogue))
    found.extend(_sigla_instruments(sentence, index, citing_id, catalogue, abbreviations))
    return found


def _act_instruments(sentence: str, index, citing_id: str, catalogue: dict) -> list[str]:
    rows = []
    # Acts introduced only as later amendments are not the citation's target.
    cut = _LATER_AMEND.search(sentence)
    region = sentence[: cut.start()] if cut else sentence
    for match in _ACT_ONE.finditer(region):
        if index is None:
            rows.append("unresolved")
            continue
        label, _body = _act_label(match.group("word"), match.group("num"), index, citing_id)
        rows.append(_as_result(label, citing_id, catalogue))
    return rows


def _title_instruments(sentence: str, index, citing_id: str, catalogue: dict) -> list[str]:
    rows = []
    if _CONVENCAO.search(sentence) or _CARTA.search(sentence):
        rows.append("unresolved")
    for match in _CUE.finditer(sentence):
        phrase = sentence[match.start() : match.start() + 180]
        phrase = re.split(r"[.;:\n«»]", phrase, maxsplit=1)[0]
        approver = _APPROVER.search(phrase)
        title = phrase[: approver.start()] if approver else phrase
        title = re.split(r"\s+e\s+(?:do|da|no|na)\s+", title, maxsplit=1)[0]
        if _bare_self_title(title):
            continue
        title_result = _match_title(title, index, citing_id, catalogue)
        if title_result == "self":
            continue
        if title_result not in {None, "unresolved", SKIP}:
            rows.append(title_result)
            continue
        if approver:
            act_match = _ACT_ONE.search(phrase[approver.end() :])
            if act_match and index is not None:
                label, _body = _act_label(act_match.group("word"), act_match.group("num"), index, citing_id)
                rows.append(_as_result(label, citing_id, catalogue))
                continue
        rows.append("unresolved")
    return rows


# «daquela lei orgânica», «daquele diploma». Not «do presente decreto-lei».
_OTHER_ANAPHORA = re.compile(
    r"\b(?:daquela|daquele|desse|dessa|do mesmo|da mesma|do referido|da referida|"
    r"do citado|da citada)\s+(?:lei(?:\s+organica)?|diploma|decreto-lei|decreto|"
    r"portaria|codigo|regime|regulamento)\b"
)


def _bare_portaria(sentence: str) -> bool:
    """True when the sentence says Portaria and does not give it a number."""
    folded = fold(sentence)
    if not re.search(r"\bportaria\b", folded):
        return False
    return re.search(r"\bportaria\s+n\b", folded) is None


def _bare_self_title(title: str) -> bool:
    """``do código`` / ``do regime`` with no further name is this diploma.

    ``do regulamento`` with no further name is not: it is the instrument defined
    earlier, often an EU regulation («adiante designado por regulamento»).
    ``do presente regulamento`` is explicit self-reference and is handled first.
    ``dos Estatutos`` and ``Regulamento referido`` name another instrument.
    """
    folded = fold(title)
    if _SELF_PRESENT.search(folded):
        return True
    words = [word for word in folded.split() if word not in {"de", "do", "da", "dos", "das", "no", "na"}]
    return words in (["codigo"], ["regime"])


def _match_title(title: str, index, citing_id: str, catalogue: dict) -> str:
    if index is None:
        return "unresolved"
    key = _title_key(title)
    words = key.split()
    # Drop a leading particle left by "do Código …" once the cue is inside the phrase.
    if words and words[0] in {"de", "do", "da", "dos", "das"}:
        words = words[1:]
        key = " ".join(words)
    generic = {"codigo", "regime", "estatuto", "estatutos", "regulamento", "lei", "carta"}
    for size in range(len(words), 0, -1):
        candidate = " ".join(words[:size])
        if candidate in generic:
            break
        found = list(index.titles.get(candidate, []))
        if len(found) == 1:
            return _canonical(found[0][0], citing_id, catalogue)
        if len(found) > 1:
            return "unresolved"
    label, _body = _code_label(title.strip(" ,.;:"), index, citing_id, "")
    return _as_result(label, citing_id, catalogue)


def _sigla_instruments(sentence: str, index, citing_id: str, catalogue: dict, abbreviations) -> list[str]:
    known = set(CURATED) | set(_EXTERNAL_SIGLAS)
    if abbreviations is not None:
        known |= set(abbreviations.known)
    rows = []
    seen: set[str] = set()
    governed = {match.group(1) for match in _GOVERNED_SIGLA.finditer(sentence)}
    parenthetical = set(re.findall(r"\(([A-ZÁÉÍÓÚ]{2,8})\)", sentence))
    for match in _SIGLA_TOKEN.finditer(sentence):
        sigla = match.group(1)
        if sigla in seen or sigla in _SIGLA_STOP or _ROMAN.fullmatch(sigla):
            continue
        attached = sigla in governed or sigla in parenthetical or sigla in _EXTERNAL_SIGLAS or sigla in CURATED
        if abbreviations is not None and sigla in abbreviations.known:
            attached = True
        if not attached:
            continue
        seen.add(sigla)
        rows.append(_resolve_sigla(sigla, index, citing_id, catalogue, abbreviations))
    return rows


def _resolve_sigla(sigla: str, index, citing_id: str, catalogue: dict, abbreviations) -> str:
    if abbreviations is not None and sigla in abbreviations.resolved:
        return _canonical(abbreviations.resolved[sigla], citing_id, catalogue)
    if sigla == "CRP":
        # The designation index also uses CRP for the land registry code, so an
        # unresolved CRP stays unverifiable instead of being forced onto one act.
        resolved = _match_title("Constituição da República Portuguesa", index, citing_id, catalogue)
        if resolved not in {"unresolved", SKIP, "self"}:
            return resolved
    return "unresolved"


def _as_result(label: str, citing_id: str, catalogue: dict) -> str:
    if label in {"this", citing_id}:
        return "self"
    if label in {"ambiguous"} or str(label).startswith(("external:", "named:")):
        return "unresolved"
    if str(label).startswith(("eli/", "pt:")):
        return _canonical(label, citing_id, catalogue)
    return "unresolved"


def _canonical(label: str, citing_id: str, catalogue: dict) -> str:
    if label in {"this", citing_id}:
        return "self"
    if catalogue and label not in catalogue:
        return "unresolved"
    return label
