"""Parse the consolidated-legislation sitemap."""

from __future__ import annotations

import xml.etree.ElementTree as ET

CONSOLIDATED_SITEMAP = (
    "https://files.diariodarepublica.pt/sitemap/legislacao-consolidada-sitemap-1.xml"
)


def parse_url_lastmod(xml_bytes: bytes) -> dict[str, str | None]:
    root = ET.fromstring(xml_bytes)
    found: dict[str, str | None] = {}
    for node in root:
        if not node.tag.endswith("url"):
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
            found[loc] = last
    return found
