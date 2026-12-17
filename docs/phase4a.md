# Phase 4a

Candidate findings only. They are AI-generated and not lawyer-reviewed. They are not legal advice and they are not a statement that an act is invalid.

The input is the frozen release `corpus/releases/2026-12-17`. `legiaudit verify-release` checks `SHA256SUMS` before a shard is opened. The release directory is not modified. `benchmark/citations.jsonl` and `benchmark/heldout/blind.jsonl` are not modified and were not used to choose the rules.

## Numbering body

The rules are in `src/legiaudit/citations/bodies.py` and in the Phase 4a section of `METHODOLOGY.md`. A citation that the rules cannot decide stays `ambiguous`.

A citation's status describes its target. `Número anterior` inside a repealed article, when the n.ºs are split and the previous n.º exists, stays `resolved`. The citing unit is recorded separately as `source_repealed`. Detectors do not emit a finding from a repealed citing unit.

`benchmark/heldout/dev.jsonl` is the 96-case file used while the rules were written. It is not held-out and it is not a CI gate.

`benchmark/heldout/phase4a-blind.jsonl` was drawn after the parser stopped changing. Seed `auditoria-legislativa-phase4a-blind-v2`. Sixty-one cases: fourteen from each of act-collision, multi-body, range and unsplit-número, and all five remaining relative-cross citations. Score, not used to change the parser: precision 1, recall 1, structure 0.9016, status 0.8033. Twelve rows miss on structure or status. That score is the Phase 4a gate.

On the frozen benchmark the score is precision 0.9895, recall 0.9895, structure 0.8511, status 0.8883. The gate floor is structure 0.8511 and status 0.883 (the Phase 3 after score). Structure is above the Phase 3 after score of 0.8298. The Phase 3 blind set scores precision 1, recall 1, structure 0.975, status 0.925, above its own baseline.

## Recall sample

300 articles were drawn, seed `auditoria-legislativa-phase4a-recall-v2`, lowest `sha256` of the seed, a newline, the canonical id, a newline and the article eId. 147 contain a citation marked by an independent reader. There are 327 citations.

The reader is not the citation parser, and the parser was not called while the labels were written. The method is in `benchmark/recall_sample/README.md`. An earlier 160-article sample was withdrawn because its labels were copied from parser output.

Score, computed once and not used to change the parser: precision 0.9511, recall 0.893, structure 0.9692, status 0.9726. By stratum, recall is internal 0.8491, relative 0.9881, other-act 0.875, external-name 0.7778, EU 1, historical 0.9167. EU structure accuracy is 0.6429. Counts are in `reports/phase4a/recall-baseline.json`.

## Detectors

`legiaudit detect` writes `findings.jsonl.zst` under `--data-dir` (outside git) and a compact report under `--reports-dir`. Faults listed in `lean/numbering-bodies.json` are marked `proven in Lean`. `--emit-lean` regenerates that list and the Lean shard. The schema is `schemas/audit-finding.schema.json`.

A numbering gap is an integer strictly between the first and last article of that body. A body that starts at artigo 6.º has no gap before 6. A number stored in another body of the same act is not a gap. `(Revogado.)`, an `-A`/`-B` insertion, and a number the text itself marks as revoked, omitted or suppressed are not gaps. `consolidation_slip` is used only when an amends, rectifies, amendment-note or republishes relation names the missing article. Other gaps, duplicates and order breaks are `tagging_parser_gap`.

Alínea lists treat `i)`, `ii)`, `iii)` as subalíneas. Portuguese lists skip `k`, `w` and `y`. A quoted `Artigo N.º` or a new `N -` starts another list. A suffix of one or more letters (`A`, `AA`, `BE`) is well formed.

When a citation the resolver cannot attach is followed by another act or code, it is not checked against the citing act and no finding is emitted.

On all 6,099 acts the distinct findings are 12,873. The dump has 13,459 rows because 586 rows repeat an id; a repeat is not a second defect. `broken_reference` 11,580. `numbering_integrity` 1,293. Status `candidate` 12,854 and `proven in Lean` 19. Classes: confirmed enacted defect 9,163, repealed placeholder 2,417, consolidation slip 693, tagging/parser gap 420, editorial 180.

The Lean shard proves the extracted article-fault list for 12 small bodies (8 faulty, 4 clean, at most 25 articles), 19 faults, with `decide` and no `sorry` or `native_decide`. A proved row means the list matches the kernel. It is not a court verdict.

### Precision sample

Drawn after the detector code stopped changing. Seed `auditoria-legislativa-phase4a-precision-v1`, lowest `sha256(seed + finding id)`. Forty distinct findings per detector and fifteen per class. Each was read against the Portuguese sentence and the stored article list. The review is in `benchmark/findings_review/phase4a.jsonl`. It is AI-generated and not lawyer-reviewed.

| Sample | n | Precision |
| --- | --- | --- |
| broken_reference | 40 | 0.625 |
| numbering_integrity | 40 | 1 |
| confirmed_enacted_defect | 15 | 0.5333 |
| repealed_placeholder | 15 | 1 |
| editorial | 15 | 1 |
| consolidation_slip | 15 | 1 |
| tagging_parser_gap | 15 | 0.9333 |

The numbering sample had no false alarm: the rows are internal holes, real alínea skips (`a)`, `b)`, `d)`), suffix skips and order breaks. One tagging-parser row is a false alarm: the body stores only two revoked articles, and the integers between them are not a live sequence.

Fifteen of the forty broken-reference rows are false alarms. The sentence names another statute that the suppressor does not yet recognise: an abbreviation (`EBF`, `LPCJP`, `CCP`, `ETAF`), an act named before the articles (`aditado ao Decreto n.º …`), an act named after a list (`todos da Lei n.º …`), or a regime or estatutos (`Lei do Orçamento do Estado`, `Lei Geral do Trabalho`, `Regime Geral …`, `regime jurídico`, `dos Estatutos`, `Regulamento referido`). Those classes are in `CORRECTIONS.md`. They are still emitted.

### Top broken-reference targets

Distinct findings that name the same target. Five Portuguese windows for each group are in `reports/phase4a/broken-reference-examples.json`.

| Count | Target | One quote |
| --- | --- | --- |
| 55 | Decreto-Lei n.º 127/2012, artigo 5.º | «previstos no artigo 5.º do Decreto-Lei n.º 127/2012, de 21 de junho, na sua redação atual» |
| 41 | Lei n.º 12-A/2008, anexo II, artigo 6.º | «No caso previsto no n.º 2 do artigo 6.º da Lei n.º 12-A/2008, de 27 de Fevereiro» |
| 41 | Decreto-Lei n.º 555/1999, anexo II, artigo 14.º, n.º 2 | «caso seja formulado ao abrigo do n.º 2 do artigo 14.º» |
| 40 | Decreto-Lei n.º 20-A/2023, artigo 20.º | «Os artigos 12.º, 14.º, 20.º, 21.º e 28.º do Decreto-Lei n.º 20-A/2023, de 22 de março, passam a ter a seguinte redação» |
| 38 | Decreto-Lei n.º 20-A/2023, artigo 12.º | the same amending sentence |
| 31 | Decreto-Lei n.º 20-A/2023, artigo 14.º | the same amending sentence |
| 28 | Lei n.º 62/2007, artigo 109.º | «com dispensa da aplicação do n.º 7 do artigo 109.º da Lei n.º 62/2007, de 10 de setembro, na sua redação atual» |
| 27 | Decreto-Lei n.º 18/2008, anexo V, artigo 474.º, n.º 3 | «na alínea a) do n.º 3 do artigo 474.º do Código dos Contratos Públicos, aprovado em anexo ao Decreto-Lei n.º 18/2008» |
| 26 | Lei n.º 23/2007, artigo 122.º | «autorização de residência com dispensa de visto nos termos do artigo 122.º da Lei n.º 23/2007, de 4 de julho, na sua redação atual» |
| 25 | Decreto-Lei n.º 20-A/2023, artigo 28.º | the same amending sentence |

## Deferred

Temporal, logical and other editorial detectors. Act-number collisions that do not name the approving act. `Número anterior` in unsplit text. Bodies larger than 25 articles stay candidates. A following code name is not attached by the parser, because attaching it would move frozen status; the detector only suppresses the false missing finding. Abbreviations and regimes named above are still emitted.
