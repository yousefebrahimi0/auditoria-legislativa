from legiaudit.sources.dre.sitemap import (
    next_numbered_sitemap_url,
    parse_sitemap,
    parse_url_lastmod,
)

SAMPLE = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2009-34546475</loc>
    <lastmod>2024-06-25</lastmod>
  </url>
</urlset>
"""


def test_sitemap_lastmod():
    found = parse_url_lastmod(SAMPLE)
    assert found == {
        "https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2009-34546475": "2024-06-25"
    }


INDEX = b"""<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap>
    <loc>https://files.diariodarepublica.pt/sitemap/legislacao-consolidada-sitemap-1.xml</loc>
    <lastmod>2026-07-20</lastmod>
  </sitemap>
  <sitemap>
    <loc>https://files.diariodarepublica.pt/sitemap/legislacao-consolidada-sitemap-2.xml</loc>
  </sitemap>
  <sitemap>
    <loc>https://files.diariodarepublica.pt/sitemap/diario-republica-sitemap-1.xml</loc>
  </sitemap>
</sitemapindex>
"""


def test_sitemap_index_lists_every_loc():
    parsed = parse_sitemap(INDEX)
    assert parsed.kind == "index"
    assert [entry.loc for entry in parsed.entries] == [
        "https://files.diariodarepublica.pt/sitemap/legislacao-consolidada-sitemap-1.xml",
        "https://files.diariodarepublica.pt/sitemap/legislacao-consolidada-sitemap-2.xml",
        "https://files.diariodarepublica.pt/sitemap/diario-republica-sitemap-1.xml",
    ]
    assert parsed.entries[0].lastmod == "2026-07-20"
    assert parsed.entries[1].lastmod is None
    assert parse_url_lastmod(INDEX) == {}


def test_next_numbered_sitemap_url():
    first = "https://files.diariodarepublica.pt/sitemap/legislacao-consolidada-sitemap-1.xml"
    second = "https://files.diariodarepublica.pt/sitemap/legislacao-consolidada-sitemap-2.xml"
    assert next_numbered_sitemap_url(first) == second
    assert next_numbered_sitemap_url("https://files.diariodarepublica.pt/sitemap/sitemap.xml") is None
