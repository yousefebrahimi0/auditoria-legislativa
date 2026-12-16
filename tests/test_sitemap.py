from legiaudit.sources.dre.sitemap import parse_url_lastmod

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
