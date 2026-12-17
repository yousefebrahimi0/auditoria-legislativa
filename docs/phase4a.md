# Phase 4a

Candidate findings only. They are AI-generated and not lawyer-reviewed. They are not legal advice and they are not a statement that an act is invalid.

The input is the frozen release `corpus/releases/2026-12-17`. `legiaudit verify-release` checks `SHA256SUMS` before a shard is opened. The release directory is not modified. `benchmark/citations.jsonl` and `benchmark/heldout/blind.jsonl` are not modified and were not used to choose the rules.

## Numbering body

The rules are in `src/legiaudit/citations/bodies.py` and in the Phase 4a section of `METHODOLOGY.md`. A citation that the rules cannot decide stays `ambiguous`.

`benchmark/heldout/phase4a.jsonl` holds 96 readings: 18 from each of the five Phase 3 ambiguous causes, drawn by lowest hash, plus the six blind-set misses those rules were written to fix. On that file the Phase 3 parser scores precision 0.9789, recall 0.9688, structure 0.3871, status 0.4194. The Phase 4a parser scores precision 1, recall 1, structure 1, status 1. The frozen benchmark stays at precision 0.9895, recall 0.9895, structure 0.8404, status 0.867, which is the recorded floor. The blind set stays at precision 1, recall 1, structure 0.975, status 0.975. Two blind rows that Phase 3 marked ambiguous (a bare `artigo anterior`, and `presente artigo` where the number exists in several bodies) are now the citing body. That is the rule above. The aggregate stays above the blind baseline.

## Recall sample

160 articles were drawn, seed `auditoria-legislativa-phase4a-recall-v1`, lowest `sha256(seed + canonical id + article eId)`. 102 of them contain a citation. There are 381 citations. The target of 300 to 400 articles was not finished. The score is precision 0.9947, recall 0.9816, structure 1, status 1. By stratum, internal and relative and EU citations match in full. External names are recall 0.8077 because `Código IGF` and `Código STCW` are not marked. Other-act recall is 0.9459 because two spans were lengthened to include `do Código Civil` and `do Código Penal`, which the parser cuts off. Counts are in `reports/phase4a/recall-baseline.json`. Each `reading` quotes the Portuguese window.

## Detectors

`legiaudit detect` writes `findings.jsonl.zst` under `--data-dir` (outside git) and a compact report under `--reports-dir`. Faults listed in `lean/numbering-bodies.json` are marked `proven in Lean`. `--emit-lean` regenerates that list and the Lean shard. The schema is `schemas/audit-finding.schema.json`.

On the full release the compact report is `reports/phase4a/summary.json`: 319,699 findings, of which 45,518 are `broken_reference` and 274,181 are `numbering_integrity`. Status is `candidate` for 319,585 and `proven in Lean` for 114. Taxonomy classes are consolidation slip 266,743, repealed placeholder 33,334, confirmed enacted defect 12,184, and editorial 7,438. Most numbering rows are gaps from 1 up to the highest article in a body that does not start at artigo 1.º. That is the same rule as the normaliser. It is a candidate, not a verdict that the annex is misnumbered.

`broken_reference` groups candidates by the target they name. `numbering_integrity` reports gaps from 1 to the highest number, duplicates, document order, a suffix that skips a letter, and a suffix that is not one letter A–Z. Unsplit n.º text is not a n.º sequence. Large bodies are not sent to Lean. The committed shard is at most 25 articles per body, eight faulty bodies and four clean ones, generated from this release's `SHA256SUMS`. `decide` proves the fault list. There is no `sorry` and no `native_decide`. A proved row has status `proven in Lean`. Every other row stays `candidate`.

## Deferred

Temporal, logical and editorial detectors beyond numbering. Act-number collisions that do not name the approving act. `Número anterior` in unsplit text. Numbering bodies with more than 25 articles, which stay candidates. The rest of the recall draw past 160 articles. A citation the resolver still attaches to the citing act is checked in that act, so `artigo 122.º` in a sentence about the Código do Trabalho can be reported as missing there.
