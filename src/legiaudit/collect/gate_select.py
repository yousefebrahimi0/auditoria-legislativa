"""Seeded, stratified draw for the contract-test gate.

The draw is a pure function of the sitemap rows and the features measured on
each probed act. The seed is fixed. Acts already in the 3-act prototype or the
citation-sample corpus are excluded so the gate is a generalisation check.
"""

from __future__ import annotations

import hashlib
from typing import Any

SEED = "auditoria-legislativa-contract-gate-v1"

QUOTAS: tuple[tuple[str, int], ...] = (
    ("no_article_tree", 2),
    ("portaria_series", 3),
    ("very_short", 3),
    ("very_long", 2),
    ("many_corrections", 3),
    ("table_heavy", 3),
    ("annex_heavy", 3),
    ("acores_drr", 2),
    ("madeira_drr", 2),
    ("acores_dlr", 3),
    ("madeira_dlr", 3),
    ("pre_1991", 4),
    ("national", 4),
)

# Sum of QUOTAS. The gate sample stays inside 30 to 50 acts.
TARGET_MIN = 30
TARGET_MAX = 50

DEFAULT_THRESHOLDS: dict[str, int] = {
    "very_long_articles": 80,
    "very_long_chars": 80_000,
    "very_short_articles": 3,
    "very_short_chars": 8_000,
    "corrections": 4,
    "tables": 3,
    "annexes": 3,
}

RELAXED_THRESHOLDS: dict[str, int] = {
    "very_long_articles": 40,
    "very_long_chars": 40_000,
    "very_short_articles": 5,
    "very_short_chars": 12_000,
    "corrections": 2,
    "tables": 1,
    "annexes": 2,
}

INITIAL_PROBES: dict[str, int] = {
    "dlr": 14,
    "drr": 10,
    "portaria": 18,
    "pre1991": 12,
    "decreto_lei": 10,
    "lei": 8,
    "other": 8,
}

FEEDERS: dict[str, tuple[str, ...]] = {
    "no_article_tree": ("portaria", "other", "drr", "lei", "decreto_lei"),
    "portaria_series": ("portaria_recent",),
    "very_short": ("portaria", "other", "drr", "dlr"),
    "very_long": ("decreto_lei", "lei", "pre1991", "other"),
    "many_corrections": ("pre1991", "decreto_lei", "lei", "dlr"),
    "table_heavy": ("portaria", "other", "drr", "decreto_lei"),
    "annex_heavy": ("decreto_lei", "lei", "other", "pre1991"),
    "acores_drr": ("drr",),
    "madeira_drr": ("drr",),
    "acores_dlr": ("dlr",),
    "madeira_dlr": ("dlr",),
    "pre_1991": ("pre1991",),
    "national": ("lei", "decreto_lei", "other"),
}

# A hash sample of every portaria stays on older two-part numbers. The series
# form (109/2024/1, and a lettered supplement such as 322-B/2024/1) shows up
# from 2024, so that quota is fed from portarias of this year on.
SERIES_YEAR = 2024
MAX_PROBES = 160
EXTRA_PER_ROUND = 6
SERIES_EXTRA = 12

ALGORITHM = """\
Seed string: auditoria-legislativa-contract-gate-v1.
Rank key: sha256(seed + newline + consolidated URL), hex.
Exclude every URL in the 3-act prototype and the citation-sample list.
Skip a sitemap row with no lastmod.
Pool an act by its URL: decreto-legislativo-regional, decreto-regulamentar-regional,
portaria, year < 1991, decreto-lei, lei, otherwise other.
Probe the seeded head of each pool (see initial_probes). If a quota is still
open, probe further down the feeder pools for that quota, up to 160 acts.
portaria_series is fed from portarias of 2024 on (pool portaria_recent). The
series suffix is the DRE number shape number/year/series, and the number may
carry a letter (109/2024/1, 322-B/2024/1).
Thresholds start at the defaults. If a quota is still short after the probe
cap, relax once (see relaxed_thresholds) and assign again.
Assignment walks the quotas in the listed order. An act is used once, as the
primary stratum that claims it. Every flag it matches is kept on strata, so a
long annex can still be counted as very long.
pre_1991 acts are also pre_eli: the EUR-Lex ELI register applies the act-level
ELI to the 1st series from 2 January 1991. A consolidation ELI that DRE stamps
on an older record does not change that. The pre_1991 draw prefers at least
one act whose record has no ELI, and spreads types.
national is a seeded mainland act from 1991 on, with a modest article count,
so the gate is not only the hard cases.
"""


def rank_key(url: str) -> str:
    return hashlib.sha256(f"{SEED}\n{url}".encode()).hexdigest()


def pool_for(tipo: str, year: int) -> str:
    if tipo == "decreto-legislativo-regional":
        return "dlr"
    if tipo == "decreto-regulamentar-regional":
        return "drr"
    if tipo == "portaria":
        return "portaria"
    if year < 1991:
        return "pre1991"
    if tipo == "decreto-lei":
        return "decreto_lei"
    if tipo == "lei":
        return "lei"
    return "other"


def strata_for(feature: dict[str, Any], thresholds: dict[str, int]) -> list[str]:
    """Flags this act qualifies for, in quota order."""
    found: list[str] = []
    articles = int(feature["articles"])
    text_chars = int(feature["text_chars"])
    corrections = int(feature["rectifies"]) + int(feature["republishes"])
    tables = int(feature["html_tables"]) + int(feature["table_headings"])
    if articles == 0:
        found.append("no_article_tree")
    if feature["tipo"] == "portaria" and _series_suffix(str(feature["number"])):
        found.append("portaria_series")
    if 1 <= articles <= int(thresholds["very_short_articles"]) and text_chars <= int(thresholds["very_short_chars"]):
        found.append("very_short")
    long_articles = articles >= int(thresholds["very_long_articles"])
    long_text = text_chars >= int(thresholds["very_long_chars"])
    if long_articles or long_text:
        found.append("very_long")
    if corrections >= int(thresholds["corrections"]):
        found.append("many_corrections")
    if tables >= int(thresholds["tables"]):
        found.append("table_heavy")
    if int(feature["annex_units"]) >= int(thresholds["annexes"]):
        found.append("annex_heavy")
    region = feature["region"]
    tipo = feature["tipo"]
    if tipo == "decreto-regulamentar-regional" and region == "a":
        found.append("acores_drr")
    if tipo == "decreto-regulamentar-regional" and region == "m":
        found.append("madeira_drr")
    if tipo == "decreto-legislativo-regional" and region == "a":
        found.append("acores_dlr")
    if tipo == "decreto-legislativo-regional" and region == "m":
        found.append("madeira_dlr")
    year = feature.get("year")
    if isinstance(year, int) and year < 1991:
        found.append("pre_1991")
        found.append("pre_eli")
    if _national(feature, long_articles or long_text):
        found.append("national")
    return found


def assign(
    features: list[dict[str, Any]],
    thresholds: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Pick one primary stratum per act until each quota is filled or the pool runs out."""
    limits = dict(DEFAULT_THRESHOLDS if thresholds is None else thresholds)
    annotated: list[dict[str, Any]] = []
    for feature in features:
        row = dict(feature)
        row["strata"] = strata_for(row, limits)
        annotated.append(row)
    chosen: list[dict[str, Any]] = []
    used: set[str] = set()
    for stratum, quota in QUOTAS:
        need = quota
        pool = [row for row in annotated if stratum in row["strata"] and row["url"] not in used]
        while need > 0 and pool:
            best = min(pool, key=lambda row: _preference(stratum, row, chosen))
            pool.remove(best)
            picked = dict(best)
            picked["primary_stratum"] = stratum
            picked["why"] = _why(picked)
            chosen.append(picked)
            used.add(str(best["url"]))
            need -= 1
    chosen.sort(key=lambda row: (str(row["primary_stratum"]), str(row["rank"])))
    return chosen


def shortfalls(chosen: list[dict[str, Any]]) -> dict[str, int]:
    counts = {stratum: 0 for stratum, _quota in QUOTAS}
    for row in chosen:
        primary = str(row["primary_stratum"])
        if primary in counts:
            counts[primary] += 1
    return {stratum: quota - counts[stratum] for stratum, quota in QUOTAS if counts[stratum] < quota}


def _national(feature: dict[str, Any], is_long: bool) -> bool:
    year = feature.get("year")
    if not isinstance(year, int) or year < 1991 or is_long:
        return False
    if feature["region"] != "p":
        return False
    if feature["tipo"] not in {"lei", "decreto-lei", "decreto-regulamentar", "decreto"}:
        return False
    articles = int(feature["articles"])
    return 4 <= articles <= 60


def _series_suffix(number: str) -> bool:
    """DRE series form: 109/2024/1 or a lettered supplement 322-B/2024/1."""
    parts = [part.strip() for part in number.split("/")]
    if len(parts) != 3:
        return False
    head, year, series = parts
    if not (year.isdigit() and len(year) == 4 and series.isdigit() and series != "0"):
        return False
    base = head.split("-", 1)[0]
    return base.isdigit()


def _preference(stratum: str, row: dict[str, Any], chosen: list[dict[str, Any]]) -> tuple[Any, ...]:
    rank = str(row["rank"])
    if stratum == "very_long":
        return (-int(row["articles"]), -int(row["text_chars"]), rank)
    if stratum == "very_short":
        return (int(row["articles"]), int(row["text_chars"]), rank)
    if stratum == "many_corrections":
        return (-(int(row["rectifies"]) + int(row["republishes"])), rank)
    if stratum == "table_heavy":
        return (-(int(row["html_tables"]) + int(row["table_headings"])), rank)
    if stratum == "annex_heavy":
        return (-int(row["annex_units"]), rank)
    if stratum == "pre_1991":
        already = [item for item in chosen if item["primary_stratum"] == "pre_1991"]
        tipo_n = sum(1 for item in already if item["tipo"] == row["tipo"])
        needs_bare = not any(not item["has_eli"] for item in already) and not row["has_eli"]
        # A record with no ELI sorts first until one has been picked.
        eli_rank = 0 if needs_bare or not row["has_eli"] and not already else 1
        if any(not item["has_eli"] for item in already):
            eli_rank = 0
        return (eli_rank, tipo_n, rank)
    return (rank,)


def _why(row: dict[str, Any]) -> str:
    primary = row["primary_stratum"]
    bits = [
        f"primary {primary}",
        f"{row['articles']} articles",
        f"{row['text_chars']} chars",
        f"{row['annex_units']} annex units",
        f"{row['table_headings']} table headings",
        f"{row['html_tables']} html tables",
        f"{row['rectifies']} retificações",
        f"{row['republishes']} republicações",
        f"region {row['region']}",
        f"year {row['year']}",
    ]
    if row.get("has_eli"):
        bits.append("consolidation ELI present")
    else:
        bits.append("no ELI on the record")
    return "; ".join(bits)
