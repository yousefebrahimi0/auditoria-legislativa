# Contract-test gate

Sample: **37** consolidated acts. Failed: **0** (0.0%). Hard stop if more than 5% fail once 20 acts have been checked. Gate: **pass**.

The full crawl calls `enforce_error_rate` after each normalised act
and does not fetch the next act once that raises.

Requests made: **97**. That count is the HTTP calls of the process that wrote this corpus; checkpoint hits are not counted again. Probes: 140. Sitemap sha256 `2de5b3f459e4b6d50e3c53b99012570d03fedf6df16fda541569898111377d83`.

## Selection

Seed: `auditoria-legislativa-contract-gate-v1`.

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

Thresholds used:

```json
{
  "annexes": 3,
  "corrections": 4,
  "tables": 3,
  "very_long_articles": 80,
  "very_long_chars": 80000,
  "very_short_articles": 3,
  "very_short_chars": 8000
}
```

Thresholds relaxed: False.
Shortfalls (primary quota minus filled): `{}`.

### By stratum

An act is listed under every stratum it matches. `primary:` is the quota that claimed it.

- **acores_dlr** (4): `eli/declegreg/2/2005/a`, `eli/declegreg/17/1983/a`, `eli/declegreg/41/2008/a`, `eli/declegreg/1/2015/a`
- **acores_drr** (3): `eli/decregulreg/22/2023/a`, `eli/decregulreg/4/2023/a`, `eli/decregulreg/16/2011/a`
- **annex_heavy** (9): `eli/dec-lei/276/2001/p`, `eli/dec-lei/151-b/2013/p`, `eli/resolconsmin/190/2026/p`, `eli/decregulreg/13/1993/m`, `eli/decregulreg/11/2020/m`, `eli/port/57/2018/p`, `eli/port/362/2024/p`, `eli/port/90/2024/p`, `eli/dec-lei/69/2011/p`
- **madeira_dlr** (4): `eli/declegreg/28-a/1999/m`, `eli/declegreg/1/1984/m`, `eli/declegreg/21/2016/m`, `eli/declegreg/2/2025/m`
- **madeira_drr** (2): `eli/decregulreg/13/1993/m`, `eli/decregulreg/11/2020/m`
- **many_corrections** (4): `eli/dec-lei/211/1998/p`, `eli/port/390/1994/p`, `eli/port/57/2018/p`, `eli/decregul/10/2015/p`
- **national** (5): `eli/dec-lei/211/1998/p`, `eli/dec-lei/209/2012/p`, `eli/dec-lei/69/2004/p`, `eli/dec-lei/15/2016/p`, `eli/dec-lei/37/2004/p`
- **no_article_tree** (4): `eli/resolconsmin/190/2026/p`, `eli/port/968/1998/p`, `eli/port/716/1994/p`, `eli/port/18209/1961/p`
- **portaria_series** (4): `eli/port/44/2025/p`, `eli/port/281/2026/p`, `eli/port/362/2024/p`, `eli/port/90/2024/p`
- **pre_1991** (7): `eli/declegreg/17/1983/a`, `eli/declegreg/1/1984/m`, `eli/dec-lei/260/1990/p`, `eli/dec-lei/232/1990/p`, `eli/dec/647/1976/p`, `eli/port/18209/1961/p`, `eli/dec-lei/185/1975/p`
- **pre_eli** (7): `eli/declegreg/17/1983/a`, `eli/declegreg/1/1984/m`, `eli/dec-lei/260/1990/p`, `eli/dec-lei/232/1990/p`, `eli/dec/647/1976/p`, `eli/port/18209/1961/p`, `eli/dec-lei/185/1975/p`
- **primary:acores_dlr** (3): `eli/declegreg/2/2005/a`, `eli/declegreg/17/1983/a`, `eli/declegreg/41/2008/a`
- **primary:acores_drr** (2): `eli/decregulreg/22/2023/a`, `eli/decregulreg/4/2023/a`
- **primary:annex_heavy** (3): `eli/dec-lei/276/2001/p`, `eli/dec-lei/151-b/2013/p`, `eli/resolconsmin/190/2026/p`
- **primary:madeira_dlr** (3): `eli/declegreg/28-a/1999/m`, `eli/declegreg/1/1984/m`, `eli/declegreg/21/2016/m`
- **primary:madeira_drr** (2): `eli/decregulreg/13/1993/m`, `eli/decregulreg/11/2020/m`
- **primary:many_corrections** (3): `eli/dec-lei/211/1998/p`, `eli/port/390/1994/p`, `eli/port/57/2018/p`
- **primary:national** (4): `eli/dec-lei/209/2012/p`, `eli/dec-lei/69/2004/p`, `eli/dec-lei/15/2016/p`, `eli/dec-lei/37/2004/p`
- **primary:no_article_tree** (2): `eli/port/968/1998/p`, `eli/port/716/1994/p`
- **primary:portaria_series** (3): `eli/port/44/2025/p`, `eli/port/281/2026/p`, `eli/port/362/2024/p`
- **primary:pre_1991** (4): `eli/dec-lei/260/1990/p`, `eli/dec-lei/232/1990/p`, `eli/dec/647/1976/p`, `eli/port/18209/1961/p`
- **primary:table_heavy** (3): `eli/declegreg/1/2015/a`, `eli/declegreg/2/2025/m`, `eli/port/90/2024/p`
- **primary:very_long** (2): `eli/dec-lei/69/2011/p`, `eli/decregul/10/2015/p`
- **primary:very_short** (3): `eli/dec-lei/185/1975/p`, `eli/port/467/2010/p`, `eli/decregulreg/16/2011/a`
- **table_heavy** (4): `eli/port/362/2024/p`, `eli/declegreg/1/2015/a`, `eli/declegreg/2/2025/m`, `eli/port/90/2024/p`
- **very_long** (8): `eli/declegreg/41/2008/a`, `eli/decregulreg/4/2023/a`, `eli/dec-lei/276/2001/p`, `eli/dec-lei/151-b/2013/p`, `eli/declegreg/2/2025/m`, `eli/port/90/2024/p`, `eli/dec-lei/69/2011/p`, `eli/decregul/10/2015/p`
- **very_short** (3): `eli/dec-lei/185/1975/p`, `eli/port/467/2010/p`, `eli/decregulreg/16/2011/a`

### Acts

- `eli/declegreg/2/2005/a` — Decreto Legislativo Regional n.º 2/2005/A — primary `acores_dlr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/2005-183407472
  - primary acores_dlr; 16 articles; 23262 chars; 0 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region a; year 2005; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/declegreg/17/1983/a` — Decreto Legislativo Regional n.º 17/83/A — primary `acores_dlr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/1983-912107259
  - primary acores_dlr; 4 articles; 3825 chars; 1 annex units; 0 table headings; 0 html tables; 2 retificações; 0 republicações; region a; year 1983; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/declegreg/41/2008/a` — Decreto Legislativo Regional n.º 41/2008/A — primary `acores_dlr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/2008-107749805
  - primary acores_dlr; 95 articles; 99757 chars; 0 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region a; year 2008; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/decregulreg/22/2023/a` — Decreto Regulamentar Regional n.º 22/2023/A — primary `acores_drr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar-regional/2023-915057639
  - primary acores_drr; 18 articles; 47848 chars; 2 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region a; year 2023; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/decregulreg/4/2023/a` — Decreto Regulamentar Regional n.º 4/2023/A — primary `acores_drr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar-regional/2023-207600853
  - primary acores_drr; 68 articles; 138037 chars; 2 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region a; year 2023; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/276/2001/p` — Decreto-Lei n.º 276/2001 — primary `annex_heavy` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2001-34555875
  - primary annex_heavy; 87 articles; 72199 chars; 7 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region p; year 2001; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/151-b/2013/p` — Decreto-Lei n.º 151-B/2013 — primary `annex_heavy` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2013-70122774
  - primary annex_heavy; 58 articles; 119781 chars; 7 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region p; year 2013; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/resolconsmin/190/2026/p` — Resolução do Conselho de Ministros n.º 190/2026 — primary `annex_heavy` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/resolucao-conselho-ministros/2026-1175653175
  - primary annex_heavy; 0 articles; 12297 chars; 6 annex units; 0 table headings; 0 html tables; 1 retificações; 0 republicações; region p; year 2026; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/declegreg/28-a/1999/m` — Decreto Legislativo Regional n.º 28-A/99/M — primary `madeira_dlr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/1999-1009146883
  - primary madeira_dlr; 42 articles; 25015 chars; 1 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region m; year 1999; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/declegreg/1/1984/m` — Decreto Legislativo Regional n.º 1/84/M — primary `madeira_dlr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/1984-889973562
  - primary madeira_dlr; 4 articles; 1965 chars; 0 annex units; 0 table headings; 0 html tables; 1 retificações; 0 republicações; region m; year 1984; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/declegreg/21/2016/m` — Decreto Legislativo Regional n.º 21/2016/M — primary `madeira_dlr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/2016-114513621
  - primary madeira_dlr; 28 articles; 24176 chars; 0 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region m; year 2016; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/decregulreg/13/1993/m` — Decreto Regulamentar Regional n.º 13/93/M — primary `madeira_drr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar-regional/1993-159219363
  - primary madeira_drr; 59 articles; 63442 chars; 3 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region m; year 1993; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/decregulreg/11/2020/m` — Decreto Regulamentar Regional n.º 11/2020/M — primary `madeira_drr` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar-regional/2020-182339841
  - primary madeira_drr; 21 articles; 16065 chars; 3 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region m; year 2020; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/211/1998/p` — Decreto-Lei n.º 211/98 — primary `many_corrections` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1998-177564296
  - primary many_corrections; 21 articles; 23422 chars; 0 annex units; 0 table headings; 0 html tables; 9 retificações; 0 republicações; region p; year 1998; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/390/1994/p` — Portaria n.º 390/94 — primary `many_corrections` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/1994-886672879
  - primary many_corrections; 61 articles; 34912 chars; 1 annex units; 0 table headings; 0 html tables; 9 retificações; 0 republicações; region p; year 1994; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/57/2018/p` — Portaria n.º 57/2018 — primary `many_corrections` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2018-114946609
  - primary many_corrections; 16 articles; 19772 chars; 18 annex units; 0 table headings; 0 html tables; 7 retificações; 0 republicações; region p; year 2018; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/209/2012/p` — Decreto-Lei n.º 209/2012 — primary `national` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2012-34582575
  - primary national; 19 articles; 48842 chars; 0 annex units; 0 table headings; 0 html tables; 2 retificações; 0 republicações; region p; year 2012; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/69/2004/p` — Decreto-Lei n.º 69/2004 — primary `national` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2004-107596723
  - primary national; 28 articles; 17871 chars; 1 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region p; year 2004; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/15/2016/p` — Decreto-Lei n.º 15/2016 — primary `national` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2016-946151344
  - primary national; 10 articles; 7862 chars; 0 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region p; year 2016; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/37/2004/p` — Decreto-Lei n.º 37/2004 — primary `national` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2004-156546113
  - primary national; 17 articles; 17660 chars; 2 annex units; 0 table headings; 0 html tables; 2 retificações; 0 republicações; region p; year 2004; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/968/1998/p` — Portaria n.º 968/98 — primary `no_article_tree` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/1998-169842203
  - primary no_article_tree; 0 articles; 4268 chars; 1 annex units; 0 table headings; 0 html tables; 1 retificações; 0 republicações; region p; year 1998; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/716/1994/p` — Portaria n.º 716/94 — primary `no_article_tree` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/1994-869920562
  - primary no_article_tree; 0 articles; 2997 chars; 0 annex units; 0 table headings; 0 html tables; 1 retificações; 0 republicações; region p; year 1994; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/44/2025/p` — Portaria n.º 44/2025/1 — primary `portaria_series` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2025-907746553
  - primary portaria_series; 3 articles; 8599 chars; 0 annex units; 0 table headings; 0 html tables; 1 retificações; 0 republicações; region p; year 2025; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/281/2026/p` — Portaria n.º 281/2026/1 — primary `portaria_series` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2026-1140047475
  - primary portaria_series; 18 articles; 37922 chars; 0 annex units; 0 table headings; 2 html tables; 0 retificações; 0 republicações; region p; year 2026; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/362/2024/p` — Portaria n.º 362/2024/1 — primary `portaria_series` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2024-907097174
  - primary portaria_series; 27 articles; 28456 chars; 6 annex units; 0 table headings; 6 html tables; 1 retificações; 0 republicações; region p; year 2024; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/260/1990/p` — Decreto-Lei n.º 260/90 — primary `pre_1991` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1990-979311276
  - primary pre_1991; 13 articles; 9988 chars; 0 annex units; 0 table headings; 0 html tables; 1 retificações; 0 republicações; region p; year 1990; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/232/1990/p` — Decreto-Lei n.º 232/90 — primary `pre_1991` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1990-839795002
  - primary pre_1991; 16 articles; 17909 chars; 0 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region p; year 1990; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec/647/1976/p` — Decreto n.º 647/76 — primary `pre_1991` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto/1976-213463256
  - primary pre_1991; 10 articles; 4013 chars; 0 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region p; year 1976; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/18209/1961/p` — Portaria n.º 18209 — primary `pre_1991` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/1961-919685120
  - primary pre_1991; 0 articles; 3462 chars; 0 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region p; year 1961; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/declegreg/1/2015/a` — Decreto Legislativo Regional n.º 1/2015/A — primary `table_heavy` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/2015-67396717
  - primary table_heavy; 45 articles; 27426 chars; 0 annex units; 11 table headings; 0 html tables; 0 retificações; 0 republicações; region a; year 2015; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/declegreg/2/2025/m` — Decreto Legislativo Regional n.º 2/2025/M — primary `table_heavy` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-legislativo-regional/2025-923290723
  - primary table_heavy; 128 articles; 170175 chars; 1 annex units; 14 table headings; 99 html tables; 2 retificações; 0 republicações; region m; year 2025; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/90/2024/p` — Portaria n.º 90/2024/1 — primary `table_heavy` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2024-855132042
  - primary table_heavy; 24 articles; 98880 chars; 16 annex units; 0 table headings; 30 html tables; 0 retificações; 0 republicações; region p; year 2024; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/69/2011/p` — Decreto-Lei n.º 69/2011 — primary `very_long` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/2011-56369552
  - primary very_long; 161 articles; 234051 chars; 3 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region p; year 2011; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/decregul/10/2015/p` — Decreto Regulamentar n.º 10/2015 — primary `very_long` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar/2015-74543456
  - primary very_long; 219 articles; 178609 chars; 2 annex units; 0 table headings; 0 html tables; 16 retificações; 0 republicações; region p; year 2015; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/dec-lei/185/1975/p` — Decreto-Lei n.º 185/75 — primary `very_short` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-lei/1975-181429392
  - primary very_short; 3 articles; 1309 chars; 0 annex units; 0 table headings; 0 html tables; 1 retificações; 0 republicações; region p; year 1975; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/port/467/2010/p` — Portaria n.º 467/2010 — primary `very_short` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/portaria/2010-894002398
  - primary very_short; 2 articles; 4420 chars; 0 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region p; year 2010; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass
- `eli/decregulreg/16/2011/a` — Decreto Regulamentar Regional n.º 16/2011/A — primary `very_short` — pass
  - https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar-regional/2011-131016753
  - primary very_short; 3 articles; 2698 chars; 0 annex units; 0 table headings; 0 html tables; 0 retificações; 0 republicações; region a; year 2011; consolidation ELI present
  - contracts: annex_and_tables pass, article_numbering pass, article_text pass, division_nesting pass, reference_spans pass, relation_targets pass, schema pass, status_counts pass, unique_stable_eids pass, version_and_lastmod pass

## Failure classes

No contract failures.

## Fixes

- A declaração de retificação often has an empty Numero. Its relation source id now uses the token unnumbered (pt:declaracao:unnumbered:dr{id}) instead of an empty path segment.
- Portaria series numbers are number/year/series from 2024, including a lettered supplement such as 322-B/2024/1. That quota is filled from portarias of 2024 on, because a hash sample of every portaria stayed on the older two-part numbers.

## Source-side or left as explained

Numbering gaps and repeated labels are listed on each act as explanations when the DRE tree itself omits or repeats them. They are not contract failures.

- Every pre-1991 act in the probed slice carries a consolidation ELI stamped by DRE. The draw prefers a record with no ELI, and none was available, so pre_eli is the year (before 2 January 1991) rather than a missing identifier.

## Citation benchmark

Thresholds: precision ≥ 0.85, recall ≥ 0.80, structure ≥ 0.75, status ≥ 0.75.

- Before this change, on the pre-freeze gold: precision 0.9895, recall 0.9895, structure 0.867, status 0.9096 (pass).
- After, on the current gold: precision 0.9895, recall 0.9895, structure 0.8032, status 0.867 (pass).
- Moved: True.

## Error-rate gate

`should_stop` is false until 20 acts have been checked. After that it is true when failed/total is above 0.05. This sample: 0 / 37 = 0.0. Hard stop fired: False.

