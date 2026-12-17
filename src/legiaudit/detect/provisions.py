"""Numbers that the normaliser left glued inside n.º 1.

DRE often prints ``pretensão.2 - O interessado`` with no line break. The frozen
release then stores only n.º 1, and the rest of the article sits in that text.
Those later numbers are present. They are not missing provisions.
"""

from __future__ import annotations

import re

# A new n.º after a sentence boundary, in the printed form ``.2 - Texto``.
_INLINE = re.compile(
    r"(?:^|[\.\;\:\n])\s*(\d{1,4})\s*[-–—]\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ«\"“])",
)


def inline_numbers(text: str) -> set[str]:
    return {match.group(1) for match in _INLINE.finditer(text or "")}


def numbers_present(article: dict) -> set[str]:
    """Split n.ºs plus any n.º whose text was glued onto an earlier one."""
    have = {
        str(item.get("number"))
        for item in article.get("numbers") or []
        if item.get("number") is not None
    }
    stored = article.get("inline_numbers") or []
    have.update(str(number) for number in stored)
    if not stored:
        parts = [str(article.get("text") or "")]
        parts.extend(str(item.get("text") or "") for item in article.get("numbers") or [])
        have.update(inline_numbers("\n".join(parts)))
    return have
