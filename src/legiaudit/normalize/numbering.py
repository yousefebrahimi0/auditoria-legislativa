"""Explain article-number gaps and duplicates inside one numbering body.

A gap is explained when the note lists every integer from 1 to the highest
number that the DRE tree does not label. Letter suffixes do not open a gap:
artigo 12.º-A is still number 12.
"""

from __future__ import annotations

from collections import defaultdict

from legiaudit.model.types import Article, NumberingNote

GAP_REASON = "These article numbers are not labels in the DRE fragment tree."
DUPLICATE_REASON = "DRE repeats this article label in the same numbering body."


def explain_numbering(articles: list[Article]) -> list[NumberingNote]:
    grouped: dict[str, list[Article]] = defaultdict(list)
    order: list[str] = []
    for article in articles:
        if article.body_id not in grouped:
            order.append(article.body_id)
        grouped[article.body_id].append(article)
    notes: list[NumberingNote] = []
    for body_id in order:
        body = grouped[body_id]
        notes.extend(_duplicates(body_id, body))
        notes.extend(_gaps(body_id, body))
    return notes


def _gaps(body_id: str, articles: list[Article]) -> list[NumberingNote]:
    present = {int(article.number) for article in articles if article.number.isdigit()}
    if not present:
        return []
    missing = [str(number) for number in range(1, max(present) + 1) if number not in present]
    if not missing:
        return []
    return [NumberingNote(body_id=body_id, kind="gap", numbers=missing, reason=GAP_REASON)]


def _duplicates(body_id: str, articles: list[Article]) -> list[NumberingNote]:
    counts: dict[tuple[str, str | None], int] = defaultdict(int)
    for article in articles:
        counts[(article.number, article.suffix)] += 1
    notes: list[NumberingNote] = []
    for (number, suffix), count in sorted(counts.items(), key=lambda item: (item[0][0], item[0][1] or "")):
        if count < 2:
            continue
        notes.append(
            NumberingNote(
                body_id=body_id,
                kind="duplicate",
                numbers=[number],
                suffix=suffix,
                reason=DUPLICATE_REASON,
            )
        )
    return notes
