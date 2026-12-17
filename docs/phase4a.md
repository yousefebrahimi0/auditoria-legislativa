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

## Phase 4a.2

Finding ids are the first 20 hex characters of `sha256` of the detector, the act, the citing eId, the span `start:end`, and the target. A second row with the same id is dropped. The full run dropped 0 extra rows: 9,630 distinct findings.

`confirmed_enacted_defect` is renamed `enacted_reference_defect_candidate`. The old name said the defect was confirmed. The Phase 4a sample of that class was 0.5333. Old rows used the old string and mean this class. Amending sentences (`passa a ter a seguinte redação`, `é aditado`, `são revogados`) are `amending_formula`.

A sigla is checked against one corpus act only when the curated list and the title suffix agree. Otherwise it is unverifiable and produces no finding against the citing act. The curated list is in `src/legiaudit/citations/abbreviations.py`. `CRP` is not mapped: the corpus uses it for the Código do Registo Predial as well as the Constitution. An act named before the articles, an act that closes a list, and a regime or estatutos are handled the same way. A n.º glued onto the previous number (`pretensão.2 - O interessado`) is present.

On 6,099 acts the distinct findings are 9,630. `broken_reference` 8,337. `numbering_integrity` 1,293. Status `candidate` 9,611 and `proven in Lean` 19. Classes: enacted reference defect candidate 4,198, repealed placeholder 2,226, consolidation slip 1,784, amending formula 822, tagging/parser gap 420, editorial 180.

The frozen gate is unchanged: structure 0.8511, status 0.8883. The Phase 3 blind set is structure 0.975, status 0.925. The Phase 4a blind set is structure 0.9016, status 0.8033. Recall is precision 0.9511, recall 0.893, structure 0.9692, status 0.9726.

### Precision, new seed

Seed `auditoria-legislativa-phase4a2-precision-v1`, drawn after this code stopped changing. Review: `benchmark/findings_review/phase4a2.jsonl`. The Phase 4a sample is the before column.

| Sample | Before | After | n |
| --- | --- | --- | --- |
| broken_reference | 0.625 | 0.40 | 40 |
| numbering_integrity | 1 | 0.975 | 40 |
| enacted reference candidate | 0.5333 | 0.20 | 15 |
| amending_formula | — | 0.4667 | 15 |
| repealed_placeholder | 1 | 1 | 15 |
| editorial | 1 | 0.9333 | 15 |
| consolidation_slip | 1 | 1 | 15 |
| tagging_parser_gap | 0.9333 | 0.8667 | 15 |

Broken-reference precision 0.40 is below 0.85. The known abbreviation and list patterns from Phase 4a are not in this sample. What remains is a citation of a treaty, an EU regulation, the Constitution, a code or regime named before or after the articles, or an inserted `Artigo N.º` heading, still checked against the citing act.

### Self-reference

A citation is checked against the citing act only when the sentence names no outside instrument, or the citation itself says `do presente decreto-lei`, `da presente lei`, `deste diploma` or `do presente regime` (and the same forms for código and regulamento). A treaty, EU regulation, directive, sigla, constitution, code, regime, estatuto, lei geral or other act is an outside target. One corpus act is checked. Anything else is `external_named` / unverifiable and produces no finding. The frozen citation status is unchanged, so the gates do not move. Inserted wording is not checked against the citing act: text after `com a seguinte redação` or `redacção seguinte`, a line that is an `Artigo N.º` heading, and a republication annex. An article number more than ten past the last article this act stores is not treated as a self-citation. A missing article that an amends, rectifies, amendment-note or republishes relation names, including inside a range, is `consolidation_slip`.

`benchmark/heldout/negative-selfref.jsonl` is a short development set of the Phase 4a and Phase 4a.2 false alarms. Each sentence emits no finding. It is not a score gate.

On 6,099 acts the distinct findings are 5,221. `broken_reference` 3,928. `numbering_integrity` 1,293. Status `candidate` 5,202 and `proven in Lean` 19. Classes: enacted reference defect candidate 714, repealed placeholder 2,001, consolidation slip 1,602, amending formula 304, tagging/parser gap 420, editorial 180. Duplicate rows dropped: 0.

Seed `auditoria-legislativa-phase4a2-precision-v2`, drawn after this rule stopped changing. 80 broken references, 40 numbering findings, 15 per class. Review: `benchmark/findings_review/phase4a2b.jsonl`. The interval is a 95% Wilson interval. The Phase 4a.2 column above is the before column.

| Sample | Before | After | 95% Wilson |
| --- | --- | --- | --- |
| broken_reference (80) | 0.40 (n=40) | 0.9125 | 0.8302–0.957 |
| numbering_integrity (40) | 0.975 | 0.925 | 0.8014–0.9742 |
| enacted reference candidate (15) | 0.20 | 0.60 | 0.3575–0.8018 |
| amending_formula (15) | 0.4667 | 0.9333 | 0.7018–0.9881 |
| repealed_placeholder (15) | 1 | 1 | 0.7961–1 |
| editorial (15) | 0.9333 | 0.6667 | 0.4171–0.8482 |
| consolidation_slip (15) | 1 | 1 | 0.7961–1 |
| tagging_parser_gap (15) | 0.8667 | 1 | 0.7961–1 |

The broken-reference point estimate is 0.9125, which is above 0.85. The Wilson interval still reaches 0.8302, so the sample does not pin the rate above 0.85. The enacted-candidate class is 0.60. Seven of the eighty broken-reference rows are false alarms, one each: `daquela lei orgânica` (an anaphora the rule does not yet treat as another act), a `-AA` suffix read as `-A`, `da Portaria` with no number, `São ainda revogados` (the word `ainda` keeps it out of the repealing-clause test), a bare `do regulamento` kept as this diploma, Civil Code article numbers with no code named in the sentence, and a renumbering sentence (`passam a constituir`). Editorial precision fell to 0.6667: a suffix series that starts at `C`, `E` or `F` is reported as if `A` were skipped, and a cited `alínea i)` or a glued `b De` is read as a missing letter.

Decreto-Lei n.º 127/2012 artigo 5.º is still 54 findings, class `consolidation_slip`. Decreto-Lei n.º 20-A/2023 artigos 20.º, 12.º, 14.º and 28.º are 40, 38, 30 and 25, the same class. Lei n.º 12-A/2008 artigo 6.º remains 41 and `repealed_placeholder`.

### Targets that were investigated

Decreto-Lei n.º 127/2012, artigo 5.º (55). The consolidated chapters jump from artigo 3.º to 6.º. Amendment relations name artigo 5.º. The citations are operative. This is a DRE consolidation gap (`consolidation_slip`).

Lei n.º 12-A/2008, artigo 6.º (41). Body `anx_2` is Título II, the only artigo 6.º. It is repealed and n.º 2 is stored. It is not a mix-up between the law and an annex. Class `repealed_placeholder`.

Decreto-Lei n.º 20-A/2023, artigos 12.º, 14.º, 20.º, 21.º and 28.º. Those numbers are missing between artigo 11.º and 36.º, and amendment relations name them. Most citations are operative (`nos termos do artigo 12.º`). The sentence `passam a ter a seguinte redação` is `amending_formula`. The absence is a DRE consolidation gap.

Decreto-Lei n.º 555/99, anexo (Capítulo II) artigo 14.º n.º 2, and Decreto-Lei n.º 18/2008 (CCP) artigo 474.º n.º 3. The later n.ºs are in the text of n.º 1, glued on (`pretensão.2 -`, `seguintes.2 -`). They are no longer reported missing. The CCP body id `anx_5` is the code, titled Anexo, not Anexo V.

Lei n.º 62/2007 artigo 109.º (28) and Lei n.º 23/2007 artigo 122.º (26) are operative citations of numbers the consolidated text does not store (`consolidation_slip`). Decreto-Lei n.º 144/2008 artigo 12.º (25) is a repealed article. Decreto-Lei n.º 486/1999 artigo 367.º (24) is the Código dos Valores Mobiliários; the stored code has no artigo 367.º.

## Deferred

Temporal, consolidation and stale detectors are Phase 4b ([docs/phase4b.md](phase4b.md)). Logical detectors remain deferred. Act-number collisions that do not name the approving act. `Número anterior` in unsplit text. Bodies larger than 25 articles stay candidates. A following code name is not attached by the parser, because attaching it would move frozen status; the detector only suppresses the false missing finding. A sentence that names another statute is not checked against the citing act unless the citation itself says this diploma.
