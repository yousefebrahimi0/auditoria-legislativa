# Failed acts analysis (49 sitemap URLs)

Generated 17 Dec 2026 (WET). Investigation only; repo unchanged.

## Counts

- unpublished_stub_unidentifiable: 12
- covered_elsewhere: 37
- duplicate_sitemap_entry: 0
- not_covered_but_identifiable: 0

covered_elsewhere means the failed URL is the consolidated-page id of an amending, rectifying, revoking or TC act whose changes are recorded in the stored relations of one or more collected consolidated acts. No failed URL is a duplicate sitemap entry of a collected URL. duplicate_sitemap_entry count is 0 among the 49. not_covered_but_identifiable count is 0.

## Method

- Re-probed the DRE diploma data action for all 49 (1 request each, 1.5 s spacing): all 49 return the same empty stub with IsPublished=false, DiplomaLegis.Id=0 and empty titles.
- Web search for each exact URL (quoted and unquoted). Only 2 URLs are titled by a result that is the exact URL. Search-engine summaries that named an act without linking the exact URL were treated as unreliable and not used.
- Wayback CDX for all 49: captures only for lei/2015-75107102 and decreto-lei/1990-74711513, both JavaScript shells.
- Matched each failed consolidated id against ModificanteFragId in the 6,099 stored DRE amendment timelines of collected acts. This identified 37.
- Checked pt_lean and portugalean clones: pt_lean lists the same 49 as failed ("No diploma id"); its diploma files are git-LFS pointers; portugalean has none of the ids.

## Covered elsewhere (37)

| Failed URL | Identified act | Covering canonical_id(s) |
| --- | --- | --- |
| portaria/2026-1083306075 | Portaria n.º 154-A/2026/1 - 1.ª Série (2026-04-08) | eli/port/286/2025/p |
| resolucao-conselho-ministros/2026-1074142675 | Resolução do Conselho de Ministros n.º 55/2026 - 1.ª Série (2026-03-18) | eli/resolconsmin/39/2009/p |
| decreto-legislativo-regional/2026-1101074175 | Decreto Legislativo Regional n.º 8/2026/M - 1.ª Série (2026-04-29) | eli/declegreg/28/2016/m |
| decreto-lei/1967-1106855675 | Decreto-Lei n.º 47642 - 1.ª Série (1967-04-15) | eli/dec-lei/45103/1963/p |
| decreto/1964-1104109975 | Decreto n.º 45864 - 1.ª Série (1964-08-12) | eli/dec/44220/1962/p |
| lei/2026-1086376375 | Lei n.º 12-A/2026 - 1.ª Série (2026-04-15) | eli/dec-lei/7/2004/p, eli/lei/62/2013/p |
| lei/2015-75107102 | Lei n.º 138/2015 - 1.ª Série (2015-09-07) | eli/lei/57/2008/p |
| portaria/2004-1076917175 | Portaria n.º 508/2004 - 1.ª Série (2004-05-14) | eli/port/1109-f/2000/p |
| decreto-lei/1963-1066014775 | Decreto-Lei n.º 45400 - 1.ª Série (1963-11-30) | eli/dec-lei/45103/1963/p |
| declaracao-rectificacao/2008-1127903075 | Declaração de Rectificação n.º 29/2008 - 1.ª Série (2008-05-20) | eli/resolassrep/16/2008/p |
| despacho/2026-1101071175 | Despacho n.º 5392/2026 - 2.ª Série (2026-04-24) | eli/port/149-a/2023/p |
| declaracao-retificacao/2026-1115183575 | Declaração de Retificação n.º 15/2026/1 - 1.ª Série (2026-05-07) | eli/port/112/2026/p |
| portaria/2026-1124909175 | Portaria n.º 228/2026/1 - 1.ª Série (2026-05-20) | eli/port/54-f/2023/p |
| acordao-tribunal-constitucional/2026-1082591775 | Acórdão do Tribunal Constitucional n.º 275/2026 - 1.ª Série (2026-04-06) | eli/lei/34/2004/p, eli/port/1085-a/2004/p |
| decreto-lei/2026-1103937775 | Decreto-Lei n.º 94/2026 - 1.ª Série (2026-04-30) | eli/dec-lei/62/2020/p |
| declaracao-retificacao/2026-1076559275 | Declaração de Retificação n.º 12-A/2026/1 - 1.ª Série (2026-03-23) | eli/dec-lei/12/2026/p |
| portaria/2026-1101069775 | Portaria n.º 204/2026/1 - 1.ª Série (2026-04-29) | eli/port/150/2023/p |
| declaracao-retificacao/2026-1103925575 | Declaração de Retificação n.º 14-A/2026/1 - 1.ª Série (2026-04-29) | eli/resolconsmin/75-a/2026/p |
| decreto-lei/2026-1128249875 | Decreto-Lei n.º 110/2026 - 1.ª Série (2026-05-29) | eli/lei/32/2013/p, eli/lei/34/2015/p |
| portaria/2026-1129228775 | Portaria n.º 246-A/2026/1 - 1.ª Série (2026-06-01) | eli/port/360/2024/p, eli/port/54-a/2023/p, eli/port/54-c/2023/p |
| decreto-legislativo-regional/2024-901216551 | Decreto Legislativo Regional n.º 14/2024/A - 1.ª Série (2024-12-24) | eli/declegreg/28/2011/a, eli/declegreg/47/2008/a |
| resolucao-conselho-ministros/2026-1082898775 | Resolução do Conselho de Ministros n.º 68/2026 - 1.ª Série (2026-04-07) | eli/resolconsmin/169/2019/p |
| lei/2026-1129521675 | Lei n.º 26/2026 - 1.ª Série (2026-06-03) | eli/dec-lei/413/1998/p, eli/dec-lei/61/2013/p, eli/lei/15/2001/p, eli/lei/26/2020/p, eli/lei/41/2024/p, eli/lei/82-b/2014/p, eli/lei/82-e/2014/p |
| decreto-lei/2026-1127058775 | Decreto-Lei n.º 105/2026 - 1.ª Série (2026-05-26) | eli/dec-lei/104/2025/p, eli/dec-lei/117-a/2012/p, eli/dec-lei/132/2025/p, eli/dec-lei/134/2023/p, eli/dec-lei/14/2011/p, eli/dec-lei/189/2003/p, eli/dec-lei/197/1999/p, eli/dec-lei/43-b/2024/p, eli/dec-lei/466/1999/p, eli/dec-lei/53-b/2021/p, eli/dec-lei/60/2024/p, eli/dec-lei/86-a/2016/p, eli/decregul/35/2012/p |
| lei/1978-1071376475 | Lei n.º 61/78 - 1.ª Série (1978-07-28) | eli/dec-lei/427-b/1977/p |
| decreto-lei/2026-1127697175 | Decreto-Lei n.º 107/2026 - 1.ª Série (2026-05-28) | eli/dec-lei/87-a/2022/p |
| decreto-lei/2026-1103941775 | Decreto-Lei n.º 95/2026 - 1.ª Série (2026-04-30) | eli/dec-lei/77/2012/p, eli/dec-lei/78/2026/p |
| portaria/2026-1086146875 | Portaria n.º 158-A/2026/1 - 1.ª Série (2026-04-14) | eli/port/138-c/2021/p |
| declaracao-rectificacao/2007-1065575975 | Declaração de Rectificação n.º 63-A/2007 - 1.ª Série (2007-07-03) | eli/dec-lei/170-a/2007/p |
| portaria/2026-1080919975 | Portaria n.º 137/2026/1 - 1.ª Série (2026-04-01) | eli/port/153/2017/p |
| decreto-lei/2026-1073676275 | Decreto-Lei n.º 79/2026 - 1.ª Série (2026-03-17) | eli/dec-lei/72/2008/p, eli/lei/75/2021/p |
| declaracao-rectificacao/2004-1123289075 | Declaração de Rectificação n.º 66/2004 - 1.ª Série (2004-08-04) | eli/port/815/2004/p |
| portaria/2026-1128751375 | Portaria n.º 245/2026/1 - 1.ª Série (2026-06-01) | eli/port/186/2023/p |
| decreto-legislativo-regional/2026-1070812575 | Decreto Legislativo Regional n.º 7/2026/A - 1.ª Série (2026-03-11) | eli/declegreg/24/2012/a, eli/declegreg/29/2011/a, eli/declegreg/32/2012/a |
| decreto/1971-1106839875 | Decreto n.º 463/71 - 1.ª Série (1971-11-02) | eli/dec/44220/1962/p |
| lei/2026-1076943575 | Lei n.º 11-A/2026 - 1.ª Série (2026-03-24) | eli/lei/13/2006/p |
| rectificacao/1972-1088706975 | Rectificação - 1.ª Série (1972-05-03) | eli/dec-lei/126/1972/p |

Evidence for each row: the failed id is the `ModificanteFragId` of that act in the stored DRE amendment timeline of the covering act, and the covering act's stored relations record the change. Search titles of the exact URL confirm two of them: lei/2015-75107102 is titled "Estatuto da Ordem dos Psicólogos Portugueses", and decreto-legislativo-regional/2024-901216551 is titled "Segunda alteração ao Decreto Legislativo Regional que estrutura o Parque Marinho dos Açores".

Caveat: DRE returns no content for these pages, so we cannot see whether the page would have shown the amending act itself or the amended act. "Covered" here means the legal changes are present in the collected consolidated text of the amended act(s).

## Unpublished stubs, unidentified (12)

| Failed URL | Sitemap lastmod |
| --- | --- |
| portaria/2026-1077885175 | 2026-06-03 |
| acordao-tribunal-constitucional/2026-1074141775 | 2026-06-03 |
| decreto-lei/1963-1068978075 | 2026-06-03 |
| decreto-lei/2026-1085023375 | 2026-06-03 |
| decreto-lei/1990-74711513 | 2024-06-25 |
| portaria/2025-1086844075 | 2026-06-03 |
| decreto/1954-1076922075 | 2026-06-03 |
| portaria/2026-1076927275 | 2026-06-03 |
| decreto-lei/1962-1085021675 | 2026-06-03 |
| despacho/2020-853137765 | 2026-07-09 |
| decreto-lei/1964-1090536075 | 2026-06-03 |
| portaria/2026-1067115295 | 2026-04-07 |

All 12 return the same empty unpublished stub. None appears in any stored timeline, none is titled by a search result for the exact URL, and only decreto-lei/1990-74711513 has Wayback captures (JavaScript shell only). Identity: unknown. The text cannot be obtained from DRE while the page is unpublished. PGDL is compare-only and must never be stored, so it is not a source for filling these.

Search-engine summaries suggested identities for some of these (for example DL 138/90 for 1990-74711513, Lei 71/78 for 1978-1071376475), but none linked the exact URL, and some contradicted each other between searches. They were not used.

## Duplicate collected act: Decreto Regulamentar n.º 31/83

- canonical_id: `eli/decregul/31/1983/p`
- URLs: https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar/1983-202345754, https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar/1983-202402835
- Two different sitemap URLs normalise to the same canonical_id. Both were collected (progress marks both done), but the second write (1983-202402835, 23:24:55 UTC = 23:24 WET) overwrote the first (1983-202345754, 23:24:52 UTC). The stored normalised file and the intermediate record belong to 1983-202402835. This is why 6,099 done records give 6,098 normalised act files.
- Different DRE DiplomaLegis ids (312835 vs 297783). Lost version 202345754: 57 fragments, includes Artigo 12.º as its own fragment, no Anexo I-V. Kept version 202402835: 69 fragments, Artigo 12.º text is inside the Capítulo IV division, plus Anexo I (código deontológico), Anexo II-1..5, III-1..5, IV placeholders "(ver documento original)" and Anexo V. Artigo 30.º differs (lost version has an extra n.º 4). Same amendment timeline (Lei 14/2015, DL 229/2006). Raw responses of the lost version are still stored locally and unreferenced by the normalised files.
- open: decide which version to keep or keep both under distinct ids; the pipeline should detect canonical_id collisions instead of overwriting.

## Open items

- Identity of the 12 unpublished stubs is unknown.
- Common Crawl index lookups were incomplete (index server mostly timing out) and were stopped while wrapping up; not used as evidence.
- Whether each unpublished consolidated page would have shown the amending act or the amended act cannot be checked because DRE returns no content.
