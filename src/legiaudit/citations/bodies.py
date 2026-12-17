"""Choose one numbering body when the same article number exists in several.

Portuguese consolidations often print an approving decree and one or more annexes,
each with its own artigo 1.º. A bare number is ambiguous until the sentence shows
which sequence it means. The rules below are applied in order. A cue that names a
sequence the cited numbers do not occupy stays ambiguous: it does not fall through
to a weaker guess.

1. Anaphora (``daquele diploma``, ``desse decreto``, ``do mesmo código``,
   ``do referido regime``, and the same with ``citado`` / ``referida``) points at
   an act named earlier in the sentence. It is not the citing unit's own body.
2. ``aprovado como anexo II`` or ``do anexo II`` selects the body whose title is
   that annex, when every cited article number exists there.
3. ``do anexo``, ``no anexo`` or ``aprovado em anexo``, without a numeral, selects
   the annex when exactly one annex body holds every cited number. The citing
   annex wins when it is one of several.
4. ``do presente diploma``, ``deste diploma``, ``neste diploma``, ``do presente
   decreto``, ``do presente decreto-lei`` or ``da presente lei`` selects the
   approving decree (body id ``dec``) when the numbers exist there.
5. ``do código``, ``no código``, ``do presente código``, ``deste código`` or
   ``neste código`` selects a non-decree body. The citing body wins when it is
   one of them; otherwise only a single remaining body is accepted.
6. Decree versus annex, with no cue. The citing unit's own body wins when it
   holds every cited number. A bare artigo inside the decree is the decree's
   artigo; a bare artigo inside an annex is that annex's artigo.
7. A list or a range that fits exactly one body uses that body.
8. Anything still undecided, including ``número anterior`` read from text that
   was not split into n.ºs, stays ``ambiguous``.
"""

from __future__ import annotations

import re

_ANAPHORA = re.compile(
    r"\b(?:daquele|desse|dessa|do mesmo|da mesma|do referido|da referida|do citado|da citada|"
    r"dos referidos|das referidas)\s+(?:diploma|decreto-lei|decreto|lei|codigo|regime)\b"
)
_ANNEX_NO = re.compile(r"\banexo\s+([ivxlcdm]+|\d+)\b")
_ANNEX_BARE = re.compile(r"\b(?:do|no|em)\s+anexo\b|\baprovad[oa]\s+em\s+anexo\b")
_DIPLOMA = re.compile(
    r"\b(?:do|deste|neste)\s+presente\s+diploma\b|"
    r"\b(?:do|deste|neste)\s+presente\s+decreto-lei\b|"
    r"\b(?:do|deste|neste)\s+presente\s+decreto\b|"
    r"\b(?:da|desta|nesta)\s+presente\s+lei\b|"
    r"\bpresente\s+diploma\b|\bdeste\s+diploma\b|\bneste\s+diploma\b"
)
_CODE = re.compile(
    r"\b(?:do|no|deste|neste)\s+(?:presente\s+)?codigo\b|\bpresente\s+codigo\b"
)


def cue_window(following: str) -> str:
    """Words that can still be about this citation.

    A comma, colon or full stop starts another clause. ``publicado em anexo``
    later in that next clause is not a cue for the citation just read.
    """
    text = following or ""
    cut = len(text)
    for sep in (",", ";", ".", ":", "\n"):
        index = text.find(sep)
        if index != -1:
            cut = min(cut, index)
    return text[:cut]


def following_is_anaphora(following: str) -> bool:
    """True when the words after a citation point at an earlier act, not this one."""
    from legiaudit.citations.extract import fold

    return _ANAPHORA.search(fold(cue_window(following))) is not None


def choose_numbering_body(
    act,
    citing_body: str | None,
    per_article_bodies: list[set[str]],
    following: str,
) -> str | None:
    """Return the body id to use, or ``None`` when the citation stays ambiguous.

    ``per_article_bodies`` has one set per cited article number (the start article
    of a range). Empty input stays ambiguous.
    """
    from legiaudit.citations.extract import fold

    sets = [item for item in per_article_bodies if item]
    if not sets:
        return None
    viable = set.intersection(*sets)
    if not viable:
        return None
    if len(sets) == len(per_article_bodies) and all(len(item) == 1 for item in sets) and len(viable) == 1:
        return next(iter(viable))

    after = fold(cue_window(following))
    if _ANAPHORA.search(after):
        return None

    numbered = _ANNEX_NO.search(after)
    if numbered:
        return _annex_by_title(act, numbered.group(1), viable)

    if _ANNEX_BARE.search(after):
        annexes = [body for body in viable if _is_annex(body)]
        if citing_body in annexes:
            return citing_body
        if len(annexes) == 1:
            return annexes[0]
        return None

    if _DIPLOMA.search(after):
        return "dec" if "dec" in viable else None

    if _CODE.search(after):
        codes = [body for body in viable if body != "dec"]
        if citing_body in codes:
            return citing_body
        if len(codes) == 1:
            return codes[0]
        return None

    if citing_body and citing_body in viable:
        return citing_body
    if len(viable) == 1:
        return next(iter(viable))
    return None


def _is_annex(body_id: str) -> bool:
    return body_id == "anx" or body_id.startswith("anx_")


def _annex_by_title(act, numeral: str, viable: set[str]) -> str | None:
    from legiaudit.citations.extract import fold

    token = fold(numeral)
    found: list[str] = []
    for body in getattr(act, "numbering_bodies", []) or []:
        body_id = str(getattr(body, "id", "") or "")
        title = fold(str(getattr(body, "title", "") or ""))
        if body_id not in viable:
            continue
        if re.search(rf"\banexo\s+{re.escape(token)}\b", title):
            found.append(body_id)
    if len(found) == 1:
        return found[0]
    return None
