"""Canonical ids. ELI when DRE publishes one, otherwise a DR-id fallback.

ELI for acts in the 1st series starts in 1991. The Código Civil (1966) has no
act-level ELI that resolves, so it uses pt:{type}:{number}:{year}:dr{id}.
"""

from __future__ import annotations

import re
from typing import Any

import yaml

from legiaudit.paths import config_dir

ELI_RE = re.compile(
    r"/eli/(?P<eli_type>[^/]+)/(?P<number>[^/]+)/(?P<year>\d{4})/(?P<region>[pam])/cons/",
    re.IGNORECASE,
)


def load_act_types() -> dict[str, str]:
    data = yaml.safe_load((config_dir() / "act_types.yml").read_text(encoding="utf-8"))
    return {str(key): str(value) for key, value in data["slug_to_eli"].items()}


def canonical_identity(
    *,
    type_slug: str,
    number: str,
    year: int | None,
    frag_id: str,
    eli_url: str | None,
    is_regional: bool,
    number_suffix_region: str | None = None,
) -> tuple[str, str | None, str | None, str]:
    """Return canonical_id, eli path, eli_type and region (p, a or m)."""
    eli_types = load_act_types()
    eli_type = eli_types.get(type_slug)
    region = "p"
    eli_path: str | None = None
    if eli_url:
        match = ELI_RE.search(eli_url)
        if match:
            eli_type = match.group("eli_type")
            region = match.group("region").lower()
            eli_path = (
                f"eli/{eli_type}/{match.group('number')}/{match.group('year')}/{region}"
            )
    if region == "p":
        region = _region_from_number(number) or number_suffix_region or region
    if is_regional and region == "p":
        guessed = _region_from_number(number)
        if guessed:
            region = guessed
    if eli_path:
        return eli_path, eli_path, eli_type, region
    fallback_type = eli_type or type_slug
    year_part = str(year) if year is not None else "unknown"
    safe_number = number or "unknown"
    return f"pt:{fallback_type}:{safe_number}:{year_part}:dr{frag_id}", None, eli_type, region


def file_stem(canonical_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", canonical_id)


def eli_url_from_diploma(diploma: dict[str, Any]) -> str | None:
    detail = diploma.get("ConsolidadaConteudoDetalhe") or {}
    frag = detail.get("DiplomaFrag") or {}
    url = frag.get("ELI")
    if isinstance(url, str) and url.strip():
        return url.strip()
    return None


def is_regional_diploma(diploma: dict[str, Any]) -> bool:
    detail = diploma.get("ConsolidadaConteudoDetalhe") or {}
    legis = detail.get("DiplomaLegis") or {}
    return bool(legis.get("IsRegional"))


def number_from_diploma(diploma: dict[str, Any]) -> str:
    detail = diploma.get("ConsolidadaConteudoDetalhe") or {}
    legis = detail.get("DiplomaLegis") or {}
    return str(legis.get("Numero") or "")


def _region_from_number(number: str) -> str | None:
    upper = number.upper().rstrip()
    if upper.endswith("/A"):
        return "a"
    if upper.endswith("/M"):
        return "m"
    return None
