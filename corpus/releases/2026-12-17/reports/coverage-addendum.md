# Coverage addendum: the 49 failed DRE URLs and the DR 31/83 collision

Written 2026-12-17 after `legiaudit renormalize` (repo main ab5c100, PR #6). `legiaudit crawl-status` has no option to record the classification of failed URLs, so it is listed here. Source: `reports/failed-acts-analysis.json`.

## Coverage summary

- Discovered sitemap URLs: 6,148
- Collected (done): 6,099 URLs, stored as 6,099 normalised act files. Two of the URLs are the two versions of Decreto Regulamentar n.º 31/83, now kept under separate ids (see below).
- Failed: 49 URLs. DRE returns an unpublished, empty diploma response for all of them.
  - 37 covered elsewhere: the URL is the consolidated-page id of an amending, rectifying, revoking or TC act whose changes are recorded in the stored relations of collected acts.
  - 12 unpublished stubs, unidentifiable: no title or text on DRE, not referenced in any stored timeline, no Wayback capture with content.
- Contract check over stored acts: 0 failures (136 before the fix). Duplicate canonical ids: 0.

## Canonical-id collision

- `eli/decregul/31/1983/p` (bare id): Decreto Regulamentar n.º 31/83, DRE URL 1983-202345754, DiplomaLegis 312835. 42 articles; Artigo 12.º is its own article; no annexes.
- `eli/decregul/31/1983/p~dr297783`: same ELI, DRE URL 1983-202402835, DiplomaLegis 297783. 41 articles; Artigo 12.º sits inside the Capítulo IV division; annexes present.
- Both consolidation dates are 2015-02-16 and both publication dates 1983-04-18, so the bare id went to the higher DiplomaLegis id (312835). Report: `reports/canonical-collisions.json`.

## 12 unpublished stubs (identity unknown)

| # | Sitemap act type | Sitemap key | Last modified | URL |
| --- | --- | --- | --- | --- |
| 1 | portaria | 2026-1077885175 | 2026-06-03 | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1077885175 |
| 2 | acordao-tribunal-constitucional | 2026-1074141775 | 2026-06-03 | https://diariodarepublica.pt/dr/legislacao-consolidada/acordao-tribunal-constitucional/2026-1074141775 |
| 3 | decreto-lei | 1963-1068978075 | 2026-06-03 | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1963-1068978075 |
| 4 | decreto-lei | 2026-1085023375 | 2026-06-03 | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2026-1085023375 |
| 5 | decreto-lei | 1990-74711513 | 2024-06-25 | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1990-74711513 |
| 6 | portaria | 2025-1086844075 | 2026-06-03 | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2025-1086844075 |
| 7 | decreto | 1954-1076922075 | 2026-06-03 | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto/1954-1076922075 |
| 8 | portaria | 2026-1076927275 | 2026-06-03 | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1076927275 |
| 9 | decreto-lei | 1962-1085021675 | 2026-06-03 | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1962-1085021675 |
| 10 | despacho | 2020-853137765 | 2026-07-09 | https://diariodarepublica.pt/dr/legislacao-consolidada/despacho/2020-853137765 |
| 11 | decreto-lei | 1964-1090536075 | 2026-06-03 | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1964-1090536075 |
| 12 | portaria | 2026-1067115295 | 2026-04-07 | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1067115295 |

## 37 failed URLs covered elsewhere

| # | Sitemap act type | Identified as | Covering stored act(s) | URL |
| --- | --- | --- | --- | --- |
| 1 | portaria | Portaria n.º 154-A/2026/1 - 1.ª Série | `eli/port/286/2025/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1083306075 |
| 2 | resolucao-conselho-ministros | Resolução do Conselho de Ministros n.º 55/2026 - 1.ª Série | `eli/resolconsmin/39/2009/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/resolucao-conselho-ministros/2026-1074142675 |
| 3 | decreto-legislativo-regional | Decreto Legislativo Regional n.º 8/2026/M - 1.ª Série | `eli/declegreg/28/2016/m` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/2026-1101074175 |
| 4 | decreto-lei | Decreto-Lei n.º 47642 - 1.ª Série | `eli/dec-lei/45103/1963/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1967-1106855675 |
| 5 | decreto | Decreto n.º 45864 - 1.ª Série | `eli/dec/44220/1962/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto/1964-1104109975 |
| 6 | lei | Lei n.º 12-A/2026 - 1.ª Série | `eli/dec-lei/7/2004/p`, `eli/lei/62/2013/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2026-1086376375 |
| 7 | lei | Lei n.º 138/2015 - 1.ª Série | `eli/lei/57/2008/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2015-75107102 |
| 8 | portaria | Portaria n.º 508/2004 - 1.ª Série | `eli/port/1109-f/2000/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2004-1076917175 |
| 9 | decreto-lei | Decreto-Lei n.º 45400 - 1.ª Série | `eli/dec-lei/45103/1963/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1963-1066014775 |
| 10 | declaracao-rectificacao | Declaração de Rectificação n.º 29/2008 - 1.ª Série | `eli/resolassrep/16/2008/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/declaracao-rectificacao/2008-1127903075 |
| 11 | despacho | Despacho n.º 5392/2026 - 2.ª Série | `eli/port/149-a/2023/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/despacho/2026-1101071175 |
| 12 | declaracao-retificacao | Declaração de Retificação n.º 15/2026/1 - 1.ª Série | `eli/port/112/2026/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/declaracao-retificacao/2026-1115183575 |
| 13 | portaria | Portaria n.º 228/2026/1 - 1.ª Série | `eli/port/54-f/2023/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1124909175 |
| 14 | acordao-tribunal-constitucional | Acórdão do Tribunal Constitucional n.º 275/2026 - 1.ª Série | `eli/lei/34/2004/p`, `eli/port/1085-a/2004/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/acordao-tribunal-constitucional/2026-1082591775 |
| 15 | decreto-lei | Decreto-Lei n.º 94/2026 - 1.ª Série | `eli/dec-lei/62/2020/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2026-1103937775 |
| 16 | declaracao-retificacao | Declaração de Retificação n.º 12-A/2026/1 - 1.ª Série | `eli/dec-lei/12/2026/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/declaracao-retificacao/2026-1076559275 |
| 17 | portaria | Portaria n.º 204/2026/1 - 1.ª Série | `eli/port/150/2023/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1101069775 |
| 18 | declaracao-retificacao | Declaração de Retificação n.º 14-A/2026/1 - 1.ª Série | `eli/resolconsmin/75-a/2026/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/declaracao-retificacao/2026-1103925575 |
| 19 | decreto-lei | Decreto-Lei n.º 110/2026 - 1.ª Série | `eli/lei/32/2013/p`, `eli/lei/34/2015/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2026-1128249875 |
| 20 | portaria | Portaria n.º 246-A/2026/1 - 1.ª Série | `eli/port/360/2024/p`, `eli/port/54-a/2023/p`, `eli/port/54-c/2023/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1129228775 |
| 21 | decreto-legislativo-regional | Decreto Legislativo Regional n.º 14/2024/A - 1.ª Série | `eli/declegreg/28/2011/a`, `eli/declegreg/47/2008/a` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/2024-901216551 |
| 22 | resolucao-conselho-ministros | Resolução do Conselho de Ministros n.º 68/2026 - 1.ª Série | `eli/resolconsmin/169/2019/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/resolucao-conselho-ministros/2026-1082898775 |
| 23 | lei | Lei n.º 26/2026 - 1.ª Série | `eli/dec-lei/413/1998/p`, `eli/dec-lei/61/2013/p`, `eli/lei/15/2001/p`, `eli/lei/26/2020/p`, `eli/lei/41/2024/p`, `eli/lei/82-b/2014/p`, `eli/lei/82-e/2014/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2026-1129521675 |
| 24 | decreto-lei | Decreto-Lei n.º 105/2026 - 1.ª Série | `eli/dec-lei/104/2025/p`, `eli/dec-lei/117-a/2012/p`, `eli/dec-lei/132/2025/p`, `eli/dec-lei/134/2023/p`, `eli/dec-lei/14/2011/p`, `eli/dec-lei/189/2003/p`, `eli/dec-lei/197/1999/p`, `eli/dec-lei/43-b/2024/p`, `eli/dec-lei/466/1999/p`, `eli/dec-lei/53-b/2021/p`, `eli/dec-lei/60/2024/p`, `eli/dec-lei/86-a/2016/p`, `eli/decregul/35/2012/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2026-1127058775 |
| 25 | lei | Lei n.º 61/78 - 1.ª Série | `eli/dec-lei/427-b/1977/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/lei/1978-1071376475 |
| 26 | decreto-lei | Decreto-Lei n.º 107/2026 - 1.ª Série | `eli/dec-lei/87-a/2022/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2026-1127697175 |
| 27 | decreto-lei | Decreto-Lei n.º 95/2026 - 1.ª Série | `eli/dec-lei/77/2012/p`, `eli/dec-lei/78/2026/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2026-1103941775 |
| 28 | portaria | Portaria n.º 158-A/2026/1 - 1.ª Série | `eli/port/138-c/2021/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1086146875 |
| 29 | declaracao-rectificacao | Declaração de Rectificação n.º 63-A/2007 - 1.ª Série | `eli/dec-lei/170-a/2007/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/declaracao-rectificacao/2007-1065575975 |
| 30 | portaria | Portaria n.º 137/2026/1 - 1.ª Série | `eli/port/153/2017/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1080919975 |
| 31 | decreto-lei | Decreto-Lei n.º 79/2026 - 1.ª Série | `eli/dec-lei/72/2008/p`, `eli/lei/75/2021/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2026-1073676275 |
| 32 | declaracao-rectificacao | Declaração de Rectificação n.º 66/2004 - 1.ª Série | `eli/port/815/2004/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/declaracao-rectificacao/2004-1123289075 |
| 33 | portaria | Portaria n.º 245/2026/1 - 1.ª Série | `eli/port/186/2023/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1128751375 |
| 34 | decreto-legislativo-regional | Decreto Legislativo Regional n.º 7/2026/A - 1.ª Série | `eli/declegreg/24/2012/a`, `eli/declegreg/29/2011/a`, `eli/declegreg/32/2012/a` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/2026-1070812575 |
| 35 | decreto | Decreto n.º 463/71 - 1.ª Série | `eli/dec/44220/1962/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/decreto/1971-1106839875 |
| 36 | lei | Lei n.º 11-A/2026 - 1.ª Série | `eli/lei/13/2006/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/lei/2026-1076943575 |
| 37 | rectificacao | Rectificação - 1.ª Série | `eli/dec-lei/126/1972/p` | https://diariodarepublica.pt/dr/legislacao-consolidada/rectificacao/1972-1088706975 |

## Open items from the failed-acts analysis

- Identity of the 12 unpublished stubs is unknown.
- Common Crawl index lookups were incomplete (index server mostly timing out) and were stopped while wrapping up; not used as evidence.
- Whether each unpublished consolidated page would have shown the amending act or the amended act cannot be checked because DRE returns no content.
