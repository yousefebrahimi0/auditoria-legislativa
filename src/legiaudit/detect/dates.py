"""Date arithmetic for the temporal detectors.

The corpus release date is the fixed as-of day. A vacatio of "no dia seguinte"
is the publication date plus one day. "N dias após a publicação" is the
publication date plus N days. A period "até DATE" is spent when the as-of day
is after that date: the named day itself is still inside the period.

These are the rules the Lean shard proves. They are not a reading of every
vacatio formula in Portuguese law.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

# Frozen release corpus/releases/2026-12-17. Recorded on every temporal finding.
CORPUS_AS_OF = date(2026, 12, 17)

_MONTHS = {
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "março": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}

_PT_DATE = re.compile(
    r"(\d{1,2})\s+de\s+([A-Za-zçÇ]+)\s+de\s+(\d{4})",
    re.IGNORECASE,
)


def parse_pt_date(text: str) -> date | None:
    """The first ``1 de janeiro de 2020`` in ``text``, or None."""
    match = _PT_DATE.search(text or "")
    if match is None:
        return None
    return _from_match(match)


def parse_pt_dates(text: str) -> list[date]:
    found = []
    for match in _PT_DATE.finditer(text or ""):
        parsed = _from_match(match)
        if parsed is not None:
            found.append(parsed)
    return found


def _from_match(match: re.Match) -> date | None:
    month = _MONTHS.get(match.group(2).lower().replace("ç", "c"))
    if month is None:
        month = _MONTHS.get(match.group(2).lower())
    if month is None:
        return None
    try:
        return date(int(match.group(3)), month, int(match.group(1)))
    except ValueError:
        return None


def add_days(day: date, count: int) -> date:
    """Publication plus ``count`` days. ``count`` 1 is the next day."""
    return day + timedelta(days=count)


def add_years(day: date, count: int) -> date:
    """The same month and day, ``count`` years later. 29 February lands on 28."""
    year = day.year + count
    try:
        return date(year, day.month, day.day)
    except ValueError:
        return date(year, day.month, 28)


def period_expired(end: date, as_of: date = CORPUS_AS_OF) -> bool:
    """True when ``as_of`` is strictly after the last day of the period."""
    return as_of > end


def vacatio_day(publication: date, *, next_day: bool = False, days: int | None = None) -> date | None:
    """The entry day implied by a vacatio counted from publication."""
    if next_day:
        return add_days(publication, 1)
    if days is None:
        return None
    if days < 0:
        return None
    return add_days(publication, days)
