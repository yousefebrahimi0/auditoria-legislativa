"""Numbering faults inside one body.

A revoked article still occupies its number. ``(Revogado.)`` is not a gap.
A letter suffix does not open a numeric gap: artigo 12.º-A is number 12.
A body that starts at artigo 6.º has no gaps before 6. Only a missing integer
strictly between the first and last stored number is a gap. The same rule
applies to split n.ºs. DRE sometimes refuses to split n.ºs that do not start
at 1; those articles are left unsplit and are not reported as n.º gaps.
A suffix is one or more letters A–Z (`A`, `AA`, `BE`). A digit is not a suffix.
Out-of-order means document order is not
(number, suffix), with the bare article before its -A/-B insertions.
"""

from __future__ import annotations

import re

_REVOKED = re.compile(r"^\(?\s*revogad[oa]s?\.?\s*\)?$", re.IGNORECASE)
# Same marker shape as the article tree: one letter, or a roman subalínea.
_LINE_MARK = re.compile(r"^([a-z]|i{1,3}|iv|vi{0,3}|ix|x)\)\s*(.*)$", re.IGNORECASE)
_ROMAN_VALUE = {
    "i": 1,
    "ii": 2,
    "iii": 3,
    "iv": 4,
    "v": 5,
    "vi": 6,
    "vii": 7,
    "viii": 8,
    "ix": 9,
    "x": 10,
}
_OMISSION_WINDOW = re.compile(
    r"(?:revogad|omitid|suprimid).{0,60}|.{0,60}(?:revogad|omitid|suprimid)",
    re.IGNORECASE,
)
_ARTICLE_RANGE = re.compile(
    r"artigos?\s+(\d+)\.º(?:-[A-Z])?(?:\s*(?:a|e)\s+(\d+)\.º(?:-[A-Z])?)?",
    re.IGNORECASE,
)


def article_faults(rows: list[dict], *, occupied_elsewhere: set[int] | None = None) -> list[str]:
    """Fault ids for one numbering body.

    Each row has ``number`` (digits), ``suffix`` (``""`` or a letter), ``revoked``
    (bool) and is already in document order. Optional ``text`` is used only to
    see whether the body itself marks a missing number as revoked or omitted.
    ``occupied_elsewhere`` holds numbers stored in another body of the same act
    (a normaliser split). Those are not gaps of this body. The ids are stable
    and sorted.
    """
    faults: list[str] = []
    present_numbers: set[int] = set()
    seen: dict[tuple[int, str], int] = {}
    last_key: tuple[int, str] | None = None
    by_number: dict[int, set[str]] = {}
    for row in rows:
        number = int(row["number"])
        suffix = str(row.get("suffix") or "")
        present_numbers.add(number)
        key = (number, suffix)
        seen[key] = seen.get(key, 0) + 1
        by_number.setdefault(number, set()).add(suffix)
        # One letter, or the continued series AA, AB, BA. A digit or symbol is not a suffix.
        if suffix and not re.fullmatch(r"[A-Z]+", suffix):
            faults.append(f"suffix-malformed:{number}-{suffix}")
        if last_key is not None and key < last_key:
            faults.append(f"order:{number}{('-' + suffix) if suffix else ''}")
        last_key = key
    explained = _omissions_marked(rows) | set(occupied_elsewhere or ())
    if present_numbers:
        first = min(present_numbers)
        highest = max(present_numbers)
        for missing in range(first + 1, highest):
            if missing in present_numbers or missing in explained:
                continue
            faults.append(f"gap:{missing}")
    for (number, suffix), count in seen.items():
        if count > 1:
            label = f"{number}-{suffix}" if suffix else str(number)
            faults.append(f"duplicate:{label}")
    for number, suffixes in by_number.items():
        faults.extend(_suffix_skips(number, suffixes))
    return sorted(set(faults))


# Portuguese drafting does not use k, w or y as article suffixes, the same letters
# an alínea list skips. J followed by L is not a missing K.
_SUFFIX_UNUSED = set("KWY")
# A body that stores 77.º-C onwards did not lose 77.º-A. A and B often sit in the
# previous annex. An internal hole (C then E) is still a skip: the neighbours prove it.
_SUFFIX_LATE_START = set("CEF")


def _suffix_skips(number: int, suffixes: set[str]) -> list[str]:
    letters = sorted(item for item in suffixes if re.fullmatch(r"[A-Z]", item))
    if not letters:
        return []
    expected = letters[0] if letters[0] in _SUFFIX_LATE_START else "A"
    for letter in letters:
        while expected in _SUFFIX_UNUSED and expected != letter:
            expected = chr(ord(expected) + 1)
        if letter != expected:
            return [f"suffix-skip:{number}-{expected}"]
        expected = chr(ord(letter) + 1)
    return []


def number_faults(numbers: list[str]) -> list[str]:
    """Gaps, duplicates and order of split n.ºs. Unsplit text is not passed in."""
    faults: list[str] = []
    values: list[int] = []
    for raw in numbers:
        if str(raw).isdigit():
            values.append(int(raw))
    if not values:
        return []
    seen: dict[int, int] = {}
    last = None
    for value in values:
        seen[value] = seen.get(value, 0) + 1
        if last is not None and value < last:
            faults.append(f"numero-order:{value}")
        last = value
    first = min(seen)
    for missing in range(first + 1, max(seen)):
        if missing not in seen:
            faults.append(f"numero-gap:{missing}")
    for value, count in seen.items():
        if count > 1:
            faults.append(f"numero-duplicate:{value}")
    return sorted(set(faults))


# Portuguese drafting skips k, w and y. A list that goes j) then l) is complete.
_UNUSED_LETTERS = set("kwy")
_ARTICLE_HEAD = re.compile(r"^«?\s*artigo\s+\d+\.º", re.IGNORECASE)
_NUMBER_HEAD = re.compile(r"^«?\s*\d+\s*[-–—]")
_INLINE_MARK = re.compile(r"[;:]\s*([a-z])\)", re.IGNORECASE)


def alinea_faults(text: str) -> list[str]:
    """A line list that starts at ``a)`` and skips a letter.

    A citation (``alíneas a) a d)``) is not a list of provisions. Markers that
    are not at the start of a line are ignored. A block that does not start at
    ``a)`` is left alone: DRE often continues a list in the next n.º.
    ``i)``, ``ii)``, ``iii)`` are subalíneas, the same reading as the article
    tree. They are not missing alíneas. ``i)`` is the alínea only when the
    a–b–c sequence has reached ``i``.

    A quoted ``Artigo N.º`` or a new ``N -`` starts another list. Letters
    ``k``, ``w`` and ``y`` are the unused Portuguese alínea letters. An
    ellipsis line, or the expected letter glued on the previous line
    (``...;e)``), explains the hole.
    """
    if not text:
        return []
    expected = "a"
    next_roman = 1
    started = False
    previous = ""
    for line in text.splitlines():
        raw = line.strip()
        if _ARTICLE_HEAD.match(raw) or _NUMBER_HEAD.match(raw):
            expected, next_roman, started, previous = "a", 1, False, ""
            continue
        if started and re.match(r"^\)\s+\S", raw):
            # The letter before the parenthesis was stripped («i)» printed as «)»).
            # «alínea i)» cited inside an earlier item is not that missing letter.
            expected = chr(ord(expected) + 1)
            while expected in _UNUSED_LETTERS:
                expected = chr(ord(expected) + 1)
            next_roman = 1
            previous = raw
            continue
        glued = re.match(r"^([a-z])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ])", raw)
        mark = _LINE_MARK.match(raw)
        if glued and not mark:
            token = glued.group(1).lower()
            if not started:
                if token != "a":
                    continue
                started = True
            if token == expected:
                expected = chr(ord(token) + 1)
                next_roman = 1
                previous = raw
                continue
            if token < expected:
                continue
            return [f"alinea-skip:{expected}"]
        if not mark:
            continue
        token = mark.group(1).lower()
        if not started:
            if token == "a" and token not in _ROMAN_VALUE:
                started = True
            else:
                continue
        if _accept_letter(token, expected, next_roman):
            expected = chr(ord(token) + 1)
            next_roman = 1
            previous = raw
            continue
        if token in _ROMAN_VALUE and _ROMAN_VALUE[token] == next_roman:
            next_roman += 1
            continue
        # ``ii)`` and the longer romans are subalíneas. ``i)``, ``v)`` and ``x)``
        # can also be the next alínea, including after a skipped k, w or y.
        if len(token) != 1:
            continue
        if token < expected:
            # A later list inside the same text, without a heading we recognised.
            expected, next_roman, started = ("b", 1, True) if token == "a" else ("a", 1, False)
            previous = raw if token == "a" else ""
            continue
        if _inline_letter(previous, expected):
            expected = chr(ord(expected) + 1)
            if token != expected:
                return [f"alinea-skip:{expected}"]
            expected = chr(ord(token) + 1)
            next_roman = 1
            previous = raw
            continue
        if _only_unused(expected, token) or _ellipsis(previous):
            expected = chr(ord(token) + 1)
            next_roman = 1
            previous = raw
            continue
        return [f"alinea-skip:{expected}"]
    return []


def _accept_letter(token: str, expected: str, next_roman: int) -> bool:
    return token == expected and len(token) == 1 and not _prefer_roman(token, expected, next_roman)


def _only_unused(expected: str, token: str) -> bool:
    """True when every letter from ``expected`` up to but not including ``token`` is k, w or y."""
    skipped: list[str] = []
    current = expected
    while current != token and len(skipped) < 8:
        skipped.append(current)
        current = chr(ord(current) + 1)
    return bool(skipped) and current == token and set(skipped) <= _UNUSED_LETTERS


def _inline_letter(previous: str, expected: str) -> bool:
    return any(match.group(1).lower() == expected for match in _INLINE_MARK.finditer(previous))


def _ellipsis(previous: str) -> bool:
    mark = _LINE_MARK.match(previous.strip())
    if mark is None:
        return False
    return mark.group(2).strip() in {"[...]", "[…]", "...", "…"}


def _prefer_roman(token: str, expected: str, next_roman: int) -> bool:
    """``i)`` continues subalíneas unless the alínea sequence itself expects ``i``."""
    if token not in _ROMAN_VALUE:
        return False
    if token == expected:
        return False
    return _ROMAN_VALUE[token] == next_roman


def looks_revoked(text: str, epigraph: str | None, state: str) -> bool:
    if state in {"repealed", "suspended"}:
        return True
    blob = " ".join(part for part in (epigraph or "", text or "") if part).strip()
    return _REVOKED.fullmatch(blob) is not None


def _omissions_marked(rows: list[dict]) -> set[int]:
    """Article numbers the body text itself marks as revoked, omitted or suppressed."""
    found: set[int] = set()
    for row in rows:
        text = str(row.get("text") or "")
        if not text:
            continue
        for window in _OMISSION_WINDOW.findall(text):
            for match in _ARTICLE_RANGE.finditer(window):
                start = int(match.group(1))
                end = int(match.group(2) or match.group(1))
                if end < start or end - start > 40:
                    continue
                found.update(range(start, end + 1))
    return found
