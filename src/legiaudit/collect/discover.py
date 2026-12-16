"""Discover every current consolidated act from the DRE sitemaps.

Region labels come from ``config/scope.yml`` (``p``, ``a``, ``m``). A regional
decree whose URL slug does not name the island stays unresolved until the
diploma number (``/A`` or ``/M``) is known. The discovery manifest is hashed
so a run knows the total before it fetches an act.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import yaml

from legiaudit.paths import config_dir
from legiaudit.sources.dre.client import DreError, parse_consolidated_url
from legiaudit.sources.dre.sitemap import (
    CONSOLIDATED_SITEMAP,
    SITEMAP_INDEX,
    is_consolidated_sitemap_url,
    next_numbered_sitemap_url,
    parse_sitemap,
)
from legiaudit.storage.compress import dumps_canonical, sha256_bytes

# Slugs that are regional but do not say Açores or Madeira. The diploma
# number settles the island after the act is fetched.
REGIONAL_TYPES_WITHOUT_ISLAND = frozenset(
    {
        "decreto-legislativo-regional",
        "decreto-regulamentar-regional",
        "decreto-regional",
        "resolucao-assembleia-legislativa-regional",
        "resolucao-assembleia-regional",
    }
)

MAX_SITEMAP_DOCUMENTS = 30
ABSENT_SITEMAP = frozenset({403, 404})

FetchSitemap = Callable[[str], tuple[int, bytes, str] | None]


@dataclass(frozen=True)
class FetchedSitemap:
    url: str
    kind: str
    body: bytes
    sha256: str
    status: int
    final_url: str
    entries: int
    storage_key: str | None = None
    fetched_at: str | None = None


def load_scope_regions() -> frozenset[str]:
    scope = yaml.safe_load((config_dir() / "scope.yml").read_text(encoding="utf-8"))
    regions = scope.get("regions") if isinstance(scope, dict) else None
    if not isinstance(regions, list) or not regions:
        raise DreError("config/scope.yml has no regions list")
    return frozenset(str(item) for item in regions)


def load_sitemap_urls() -> tuple[str, str]:
    """Return (index URL, known consolidated sitemap URL) from config."""
    raw = yaml.safe_load((config_dir() / "sources.yml").read_text(encoding="utf-8"))
    sources = raw.get("sources") if isinstance(raw, dict) else None
    index = SITEMAP_INDEX
    consolidated = CONSOLIDATED_SITEMAP
    if isinstance(sources, list):
        for source in sources:
            if not isinstance(source, dict) or source.get("id") != "dre-sitemap":
                continue
            base = source.get("base_url")
            named = source.get("consolidated_sitemap")
            if isinstance(base, str) and base.strip():
                index = base.strip()
            if isinstance(named, str) and named.strip():
                consolidated = named.strip()
    return index, consolidated


def region_for_slug(slug: str, allowed: frozenset[str] | None = None) -> str | None:
    """Map a consolidated URL slug to ``p``, ``a``, ``m``, or None when the island is unknown."""
    allowed = load_scope_regions() if allowed is None else allowed
    text = slug.lower()
    if "madeira" in text:
        guess = "m"
    elif "acores" in text:
        guess = "a"
    elif text in REGIONAL_TYPES_WITHOUT_ISLAND:
        return None
    else:
        guess = "p"
    if guess not in allowed:
        return None
    return guess


def act_from_url(
    url: str,
    *,
    lastmod: str | None,
    sitemap_url: str,
    allowed: frozenset[str] | None = None,
) -> dict[str, Any] | None:
    try:
        tipo, key, year, frag_id = parse_consolidated_url(url)
    except DreError:
        return None
    return {
        "url": url,
        "act_type": tipo,
        "key": key,
        "year": year,
        "frag_id": frag_id,
        "lastmod": lastmod,
        "region": region_for_slug(tipo, allowed),
        "sitemap_url": sitemap_url,
    }


def discover_sitemaps(
    fetch: FetchSitemap,
    *,
    index_url: str,
    consolidated_url: str,
) -> list[FetchedSitemap]:
    """Fetch the index, every consolidated urlset it names, and numbered siblings.

    ``fetch`` returns None when the host answers 403 or 404. A missing sibling
    ends that chain. A missing required sitemap is an error.
    """
    fetched: dict[str, FetchedSitemap] = {}
    skipped: set[str] = set()

    def consider(url: str, *, required: bool) -> None:
        if url in fetched or url in skipped:
            return
        if len(fetched) >= MAX_SITEMAP_DOCUMENTS:
            raise DreError(f"Refusing to fetch more than {MAX_SITEMAP_DOCUMENTS} sitemap documents")
        got = fetch(url)
        if got is None:
            if required:
                raise DreError(f"Missing required sitemap {url}", status=404)
            skipped.add(url)
            return
        status, body, final_url = got
        try:
            parsed = parse_sitemap(body)
        except ET.ParseError as exc:
            raise DreError(f"Sitemap {url} is not XML") from exc
        if parsed.kind == "unknown":
            raise DreError(f"Sitemap {url} is neither an index nor a urlset")
        fetched[url] = FetchedSitemap(
            url=url,
            kind=parsed.kind,
            body=body,
            sha256=sha256_bytes(body),
            status=status,
            final_url=final_url,
            entries=len(parsed.entries),
        )
        if parsed.kind == "index":
            for entry in parsed.entries:
                if is_consolidated_sitemap_url(entry.loc):
                    consider(entry.loc, required=True)
            return
        if parsed.kind == "urlset" and is_consolidated_sitemap_url(url):
            nxt = next_numbered_sitemap_url(url)
            if nxt is not None:
                consider(nxt, required=False)

    consider(index_url, required=False)
    if consolidated_url not in fetched:
        consider(consolidated_url, required=True)
    ordered = list(fetched.values())
    ordered.sort(key=lambda item: item.url)
    return ordered


def acts_from_sitemaps(
    documents: list[FetchedSitemap],
    *,
    allowed: frozenset[str] | None = None,
) -> list[dict[str, Any]]:
    allowed = load_scope_regions() if allowed is None else allowed
    found: dict[str, dict[str, Any]] = {}
    for document in documents:
        if document.kind != "urlset" or not is_consolidated_sitemap_url(document.url):
            continue
        parsed = parse_sitemap(document.body)
        for entry in parsed.entries:
            act = act_from_url(
                entry.loc,
                lastmod=entry.lastmod,
                sitemap_url=document.url,
                allowed=allowed,
            )
            if act is None:
                continue
            found.setdefault(act["url"], act)
    return sorted(found.values(), key=lambda act: str(act["url"]))


def discovery_core(acts: list[dict[str, Any]], sitemaps: list[FetchedSitemap]) -> dict[str, Any]:
    """Stable payload whose sha256 is the discovery id. Storage keys are not included."""
    projected = [_projected_act(act) for act in sorted(acts, key=lambda item: str(item["url"]))]
    files = [
        {"kind": item.kind, "sha256": item.sha256, "url": item.url}
        for item in sorted(sitemaps, key=lambda item: item.url)
    ]
    return {"acts": projected, "sitemaps": files, "total": len(projected)}


def discovery_sha256(acts: list[dict[str, Any]], sitemaps: list[FetchedSitemap]) -> str:
    return sha256_bytes(dumps_canonical(discovery_core(acts, sitemaps)))


def _projected_act(act: dict[str, Any]) -> dict[str, Any]:
    return {
        "act_type": act["act_type"],
        "frag_id": act["frag_id"],
        "lastmod": act.get("lastmod"),
        "region": act.get("region"),
        "sitemap_url": act["sitemap_url"],
        "url": act["url"],
        "year": act["year"],
    }


def absent_status(exc: DreError) -> int | None:
    status = getattr(exc, "status", None)
    if isinstance(status, int) and status in ABSENT_SITEMAP:
        return status
    text = str(exc)
    for code in ABSENT_SITEMAP:
        if text.rstrip().endswith(f"-> {code}"):
            return code
    return None
