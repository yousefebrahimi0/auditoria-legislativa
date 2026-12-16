"""Parse the consolidated-legislation sitemap.

The master sitemap is an index. Consolidated acts live in
``legislacao-consolidada-sitemap-N.xml``. A later file is discovered from the
index or by probing the next numbered name until the host says it is absent.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

CONSOLIDATED_SITEMAP = (
    "https://files.diariodarepublica.pt/sitemap/legislacao-consolidada-sitemap-1.xml"
)
SITEMAP_INDEX = "https://files.diariodarepublica.pt/sitemap/sitemap.xml"

_NUMBERED = re.compile(r"^(?P<prefix>.+-)(?P<n>[0-9]+)(?P<suffix>\.xml)$", re.IGNORECASE)


@dataclass(frozen=True)
class SitemapEntry:
    loc: str
    lastmod: str | None


@dataclass(frozen=True)
class ParsedSitemap:
    kind: Literal["urlset", "index", "unknown"]
    entries: tuple[SitemapEntry, ...]


def parse_sitemap(xml_bytes: bytes) -> ParsedSitemap:
    root = ET.fromstring(xml_bytes)
    if root.tag.endswith("sitemapindex"):
        kind: Literal["urlset", "index", "unknown"] = "index"
        child_name = "sitemap"
    elif root.tag.endswith("urlset"):
        kind = "urlset"
        child_name = "url"
    else:
        return ParsedSitemap("unknown", ())
    entries: list[SitemapEntry] = []
    for node in root:
        if not node.tag.endswith(child_name):
            continue
        loc = ""
        last: str | None = None
        for child in node:
            if child.tag.endswith("loc"):
                loc = (child.text or "").strip()
            elif child.tag.endswith("lastmod"):
                text = (child.text or "").strip()
                last = text or None
        if loc:
            entries.append(SitemapEntry(loc, last))
    return ParsedSitemap(kind, tuple(entries))


def parse_url_lastmod(xml_bytes: bytes) -> dict[str, str | None]:
    parsed = parse_sitemap(xml_bytes)
    if parsed.kind != "urlset":
        return {}
    return {entry.loc: entry.lastmod for entry in parsed.entries}


def is_consolidated_sitemap_url(url: str) -> bool:
    name = urlparse(url).path.rsplit("/", 1)[-1].lower()
    return name.startswith("legislacao-consolidada-sitemap") and name.endswith(".xml")


def next_numbered_sitemap_url(url: str) -> str | None:
    """Return ``...-2.xml`` for ``...-1.xml``. Unnumbered names have no sibling."""
    path = urlparse(url).path
    name = path.rsplit("/", 1)[-1]
    match = _NUMBERED.match(name)
    if match is None:
        return None
    nxt = int(match.group("n")) + 1
    new_name = f"{match.group('prefix')}{nxt}{match.group('suffix')}"
    return url[: -len(name)] + new_name
