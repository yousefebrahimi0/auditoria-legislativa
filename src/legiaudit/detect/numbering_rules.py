"""Numbering faults inside one body.

A revoked article still occupies its number. ``(Revogado.)`` is not a gap.
A letter suffix does not open a numeric gap: artigo 12.º-A is number 12.
DRE sometimes refuses to split n.ºs that do not start at 1; those articles are
left unsplit and are not reported as n.º gaps. A suffix must be one letter A–Z.
Out-of-order means document order is not (number, suffix), with the bare
article before its -A/-B insertions.
"""

from __future__ import annotations

import re

_REVOKED = re.compile(r"^\(?\s*revogad[oa]s?\.?\s*\)?$", re.IGNORECASE)
_LINE_MARK = re.compile(r"^([a-z])\)\s+\S", re.IGNORECASE)


def article_faults(rows: list[dict]) -> list[str]:
    """Fault ids for one numbering body.

    Each row has ``number`` (digits), ``suffix`` (``""`` or a letter), ``revoked``
    (bool) and is already in document order. The ids are stable and sorted.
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
        if suffix and not re.fullmatch(r"[A-Z]", suffix):
            faults.append(f"suffix-malformed:{number}-{suffix}")
        if last_key is not None and key < last_key:
            faults.append(f"order:{number}{('-' + suffix) if suffix else ''}")
        last_key = key
    if present_numbers:
        highest = max(present_numbers)
        for missing in range(1, highest + 1):
            if missing not in present_numbers:
                faults.append(f"gap:{missing}")
    for (number, suffix), count in seen.items():
        if count > 1:
            label = f"{number}-{suffix}" if suffix else str(number)
            faults.append(f"duplicate:{label}")
    for number, suffixes in by_number.items():
        letters = sorted(item for item in suffixes if re.fullmatch(r"[A-Z]", item))
        for index, letter in enumerate(letters):
            expected = chr(ord("A") + index)
            if letter != expected:
                faults.append(f"suffix-skip:{number}-{expected}")
                break
    return sorted(set(faults))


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
    for missing in range(1, max(values) + 1):
        if missing not in seen:
            faults.append(f"numero-gap:{missing}")
    for value, count in seen.items():
        if count > 1:
            faults.append(f"numero-duplicate:{value}")
    return sorted(set(faults))


def alinea_faults(text: str) -> list[str]:
    """A line list that starts at ``a)`` and skips a letter.

    A citation (``alíneas a) a d)``) is not a list of provisions. Markers that
    are not at the start of a line are ignored. A block that does not start at
    ``a)`` is left alone: DRE often continues a list in the next n.º.
    """
    if not text or re.search(r"\balíneas?\b", text, re.IGNORECASE):
        # The word may introduce a citation and also a real list. Only the
        # line-initial markers below are read, so a citation in the chapeau
        # does not hide a later list. Do not return early.
        pass
    letters: list[str] = []
    for line in text.splitlines():
        mark = _LINE_MARK.match(line.strip())
        if mark:
            letters.append(mark.group(1).lower())
    if not letters or letters[0] != "a":
        return []
    expected = "a"
    for letter in letters:
        if letter != expected:
            return [f"alinea-skip:{expected}"]
        expected = chr(ord(expected) + 1)
    return []


def looks_revoked(text: str, epigraph: str | None, state: str) -> bool:
    if state in {"repealed", "suspended"}:
        return True
    blob = " ".join(part for part in (epigraph or "", text or "") if part).strip()
    return _REVOKED.fullmatch(blob) is not None
