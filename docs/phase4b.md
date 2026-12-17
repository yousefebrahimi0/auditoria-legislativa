# Phase 4b

Candidate findings only. They are AI-generated and not lawyer-reviewed. They are not legal advice and they are not a statement that an act is invalid.

The input is the frozen release `corpus/releases/2026-12-17`. The release directory, `benchmark/citations.jsonl`, `benchmark/heldout/blind.jsonl` and `benchmark/heldout/phase4a-blind.jsonl` are not modified. Gate floors do not drop. Every temporal finding records the as-of day `2026-12-17`, the corpus release date.

Counts are in [`reports/phase4b/summary.json`](../reports/phase4b/summary.json). The precision sample is [`reports/phase4b/precision.json`](../reports/phase4b/precision.json). Full findings stay outside git.

## Part A, carried over from Phase 4a

A suffix series whose first stored letter is `C`, `E` or `F` does not report a skip of `A`. A hole after that start (`C` then `E`) still does. Suffixes skip `K`, `W` and `Y`, as alíneas do. A line that is only `)` while a list is in progress is the expected letter. A line `b De decisões` (letter, space, capital) is that alínea.

The seven broken-reference misses are handled without changing citation status:

- `daquela lei orgânica` and the same anaphora are not checked against the citing act.
- `138.º-AA` is read as `-AA`. The parser span still stops at the first letter.
- `da Portaria` with no number is not checked. A numbered portaria still is.
- `São ainda revogados` and `passam a constituir` are `amending_formula`.
- Bare `do regulamento` is not this diploma. `do presente regulamento` still is.
- A citation whose numbers span more than 200 and reach more than ten past the last stored article is not checked against the citing act. That is the unnamed Civil Code pattern.

The self-reference rule skipped 61,681 citation checks. The sample of 40 (seed `auditoria-legislativa-phase4b-oversuppress-v1`) hid no real defect of the citing act. See [`reports/phase4b/oversuppression.json`](../reports/phase4b/oversuppression.json). Broken-reference findings fell from 5,221 to 3,784.

## Temporal

Family `temporal`. Classes `pending_repeal`, `entry_into_force`, `spent_transitional`.

`no dia seguinte` is the publication day plus one. `N dias após` is the publication day plus N. A period `até DATE` is spent only when the as-of day is after that date. The named day is still inside the period. `vigora até 31 de dezembro de 2026` is pending on 17 December 2026, not spent.

Produção de efeitos may be retroactive. A date after `efeitos`, `vigora`, `vigência`, `aplica-se`, `a partir`, `até` or `cessa` is not the entry day. A sentence with `exceção` or `salvo` is a split entry, not a conflict between two dates. An entry clause inside `passa a ter a seguinte redação` belongs to the amended act. An annex whose entry date is more than a year before this act's publication is the original diploma's entry article repeated in a consolidation, and is not flagged.

A spent transitional row may still govern situations that arose during the period. The finding says so. It is not a holding that the article is repealed.

## Consolidation

Family `consolidation`. A check runs only when the amending text states the operation and one relation names that article. Labels stored as a bare number (`5`, `5.º`, `5.º-A`) count. Wording is compared after accents and spacing are folded, and after a leading `1 -` marker is removed. A quote that is only `[...]` is not checkable. A later amendment of the same article means the earlier wording is not the text that should survive.

The new wording is taken from a quote that starts a line with `Artigo N.º`. A number mentioned only before `passa a ter` is not used.

A repeal of a n.º or an alínea does not mean the article should be gone.

`rectification_not_applied` has no row on this release. Replacements shorter than 12 folded characters (a year, for example) are not checked. `republication_newer` has no row because the relations shard contains no `republishes` verb.

## Stale

Family `stale`. The extinct-body list is [`config/extinct_entities.yml`](../config/extinct_entities.yml). Each name is a phrase an extinction formula in this corpus uses, with the source act. Names were not invented. A mention in the extinction act, or next to `extinto` or `suceder`, is not a finding.

Escudos or contos are flagged only with a number, in an article marked in force. `stale_reference` is a citation of an act that a relation repeals as a whole diploma (`diploma`, `todo o diploma`, `integralmente`), and only when that span is not already a `broken_reference`. An empty affected label is not a whole-diploma repeal. A self-citation is not included. A sentence that says the act was repealed, amended or given a new wording is not included.

## What the sample supports

Seed `auditoria-legislativa-phase4b-precision-v1`. Forty rows per class, or every row when there are fewer. The target was 0.85. Intervals are 95% Wilson.

| Class | True / n | Precision | Wilson 95% |
| --- | --- | --- | --- |
| pending_repeal | 7/7 | 1 | 0.6457–1 |
| entry_into_force | 7/8 | 0.875 | 0.5291–0.9776 |
| spent_transitional | 26/32 | 0.8125 | 0.6469–0.9111 |
| consolidation_wording | 11/40 | 0.275 | 0.1611–0.4284 |
| consolidation_added_absent | 16/16 | 1 | 0.8064–1 |
| consolidation_repeal_present | 36/40 | 0.90 | 0.7695–0.9604 |
| extinct_body | 2/2 | 1 | 0.3424–1 |
| obsolete_currency | 32/40 | 0.80 | 0.6524–0.895 |
| stale_reference | 32/40 | 0.80 | 0.6524–0.895 |
| editorial | 26/40 | 0.65 | 0.4951–0.7787 |

`spent_transitional`, `consolidation_wording`, `obsolete_currency`, `stale_reference` and `editorial` miss 0.85. The false-alarm patterns are in the precision file. The wording class is the weak one: a guillemet block often contains several article headings, and the sentence under one heading is not the rule stored for that number.

The Lean shard proves the date arithmetic, including Decreto-Lei n.º 106-A/2010, artigo 9.º (spent on 28 February 2011) and Decreto-Lei n.º 84/2017, artigo 8.º (entry on 1 July 2017, published on 21 July 2017). It does not prove that a court would call the article a defect.

## Legally doubtful points

- A lei published on 16 January that says it enters into force on 1 January is flagged. That is a common drafting pattern. The row is a candidate, not a statement that the act is void.
- `vigora até 31 de dezembro de 2026` is still in force on the as-of day.
- A spent transitional rule, and an EBF benefit whose five-year vigência has run, may have been renewed or may still apply to old facts.
- Escudos inside a quoted amendment are not this act's operative rule. Eight of the forty currency rows are that pattern.
- The two INSCOOP rows are in diplomas from 1979 and 1982. The consolidation still marks the articles in force. Whether those diplomas still have any effect is not decided here.
- There is no republicação check against this release, because the relations file does not store that verb.
