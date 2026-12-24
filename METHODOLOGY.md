# Methodology

Phase 2 records the corpus and the checks around it. Detectors and the review protocol are not built yet.

Python is the source of truth for collection and normalisation. Lean checks a frozen extract of that corpus. It proves that the declared fault list matches the extracted model (today the list is empty, because no detector has run). It does not prove that a statute is wrong, and it does not prove that the parser read the Diário da República correctly.

The corpus is the current consolidated text of each act. There is no point-in-time version history. Relations (amendments, rectifications, republications, repeals and their effective dates, DRE amendment notes, and Constitutional Court rulings with força obrigatória geral as published in the DR) are stored beside the text.

A numbering body is one article sequence. The approving decree and an annexed code are different bodies, so artigo 1.º of each is a different provision.

Public findings, when they exist, will be labelled AI-reviewed, not lawyer-reviewed. Only status `published` will count in headline numbers. Corrections go in `CORRECTIONS.md`.

## Full-corpus collection

The full crawl is the same normaliser as the prototype, over every URL in the consolidated sitemap (and any numbered sibling sitemap). Scope is the current text of each consolidated act in the regions listed in `config/scope.yml` (`p`, `a`, `m`). A regional decree whose URL does not name the island is counted once discovery has seen it, and its region is filled from the diploma number after the fetch. Relations from the DRE timeline (amendments, retificações, republicações, repeals) are stored beside that act.

Requests stay at one per second per host, with the identifying User-Agent and exponential backoff on HTTP 429, 5xx and transport errors. Each act is checked with the contract gate. The run stops when the share of failing acts is above 5% after at least 20 checked acts. Fetch failures are recorded and do not by themselves stop the run.

Progress is one JSON file per act under `<data-dir>/progress`, written by replacing the file. A later run with `--resume` (the default) skips `done` and leaves `failed` unless `--retry-failed` is set. The coverage report (`<data-dir>/reports/coverage.md` and `.json`) counts discovered, done and failed acts by region and act type, and records requests, elapsed time and an ETA. Normalised JSON for this crawl stays outside the git tree.

```bash
LEGIAUDIT_STORAGE_DIR=/workspace/auditoria-data/storage uv run legiaudit collect-full --data-dir /workspace/auditoria-data
```

## Phase 3: article trees and citations

Phase 3 reads a frozen corpus release. It does not collect from the Diário da República and it does not change the release files. `SHA256SUMS` is checked before a shard is opened.

`legiaudit parse-corpus` writes three compressed JSONL files into a data directory outside git (under `.local/` or somewhere else on disk):

- one article tree per act
- one citation per line, with one of the ten reference statuses
- one relation per line, with the source act resolved to a canonical id when the corpus has that act

Division, article and n.º identifiers are the ones the normaliser already stored. Those division identifiers use `division_eid_base`. Alíneas split from a clean list are `{parent}__al_{letter}`. Roman subalíneas under an alínea are `{parent}__sub_{i}`. Each node also carries the Akoma Ntoso element name (`book`, `title`, `chapter`, `section`, `article`, `paragraph`, `point`, `indent`, and so on). The stored identifier stays in the normaliser's shape.

The citation parser is the existing one. Phase 3 adds three readings that the European Portuguese forms need: `DL`, `DLR` and `DRR` as abbreviations of decreto-lei and the two regional decree types; `alínea b) do número anterior` keeps the alínea; `artigo anterior` is recognised in the singular (the old pattern matched the plural only). A code title matches whether the citation writes `de`, `do`, `da`, `dos` or `das`. `Código do Processo Civil` and the consolidated title `Código de Processo Civil` are the same act.

A citation that would otherwise be `resolved` becomes `pending_repeal` when a repeal or a suspension in the relations takes effect after the release date. The other false-alarm rules already in the parser stay: a journal, a cadastral article or a road number is dropped; text inside «…», a redirection (`consideram-se feitas`), a saving clause, and a repealing clause are `historical`. The note on the citation names that class. No new status name was added.

The frozen benchmark is not edited and is not used to choose these rules. The scores before the Phase 3 parser changes are in `reports/phase3/benchmark-baseline.json`. A later run fails if precision, recall, structure or status falls below those numbers. On that frozen set the later scores are higher only for `internal_relative` and `repealed_target`. The `de`/`do` particle change does not move the frozen scores.

`benchmark/heldout/targeted.jsonl` is seven cases read while those parser changes were checked. `benchmark/heldout/blind.jsonl` is a later draw: the five lowest hashes in each parser kind, plus a non-citation window from the same units, read against the act text and not used to change the parser. Its score is in `reports/phase3/blind-baseline.json`. The abbreviations `DLR` and `DL` do not occur as act citations in this release, so they are covered by unit tests.

Compact counts for the full release are in `reports/phase3/`. The citation list itself is not committed.

```bash
uv run legiaudit parse-corpus corpus/releases/2026-12-17 --data-dir .local/phase3 --with-benchmark
```

A CI job parses a deterministic subset of about twenty acts. That subset resolves citations only against itself, so its resolution rate is not the full-corpus rate.

## Phase 4a: numbering bodies and candidate findings

Phase 4a does not edit the frozen release, `benchmark/citations.jsonl` or `benchmark/heldout/blind.jsonl`. It adds a reading for which numbering body a citation means, two detectors, and a Lean check of a small numbering-fault list.

A bare artigo number that exists in the decree and in an annex is the citing unit's own body when that body contains every cited number. An explicit cue overrides that default and does not fall through: `do anexo II` (the body whose title is that annex), `do anexo` without a numeral, `do presente diploma` (the decree), `do código` (a non-decree body). `Daquele diploma` and the other anaphors stay ambiguous. The cue is only the clause immediately after the citation. A later `publicado em anexo` is a different clause. `Número anterior` inside an article whose n.ºs were not split stays ambiguous, because there is no stored neighbour. When the n.ºs are split and the previous n.º exists, the status stays `resolved` even if the citing article is repealed. `source_repealed` records that the citing unit is repealed. Status describes the target.

Five parser readings changed with that rule, each justified by a case in `benchmark/heldout/dev.jsonl` (the development file, not the held-out gate):

- `artigo 11.º e seguintes do Decreto-Lei n.º …` keeps the short span and takes the named decree.
- A code or statute title grows while the extra words are still a prefix of exactly one corpus title. `Código de Processo` alone is not a title. `Código de Processo nos Tribunais Administrativos` is.
- `alíneas a) a d), h) e i)` is the range a–d plus h and i.
- `artigos 30.º a 33.º-A` keeps the suffix on the end, stored as `article_end` `33-A`.
- `número anterior` in a repealed artigo whose n.ºs are split stays `resolved`, with `source_repealed` set.

`aprovado pela Lei n.º …` and `aprovado em anexo à Lei n.º …` pick which corpus act a repeated title means, when that act is one of the title hits. A title with several hits and no approving act stays ambiguous.

The recall sample is 300 articles, the lowest `sha256` of seed `auditoria-legislativa-phase4a-recall-v2`, the canonical id and the article eId. The labels were read from the article text by a separate reader. They were not copied from the parser. The score is a non-regression gate. It is not a lawyer's review. `benchmark/heldout/dev.jsonl` was used while the rules were written and is not a gate. `benchmark/heldout/phase4a-blind.jsonl` was drawn after the parser stopped changing and is a gate.

`legiaudit detect` writes candidate findings outside git. A finding is `broken_reference` (a citation of a missing or repealed artigo, n.º or alínea in an in-corpus act) or `numbering_integrity` (an internal gap, duplicate, disorder, broken letter sequence or malformed suffix inside one numbering body). A body that starts after artigo 1.º has no gap before its first article. A revoked artigo still occupies its number, so `(Revogado.)` is not a gap. A letter suffix, including `AA` and `BE`, does not open a numeric gap. `k`, `w` and `y` are not missing alíneas. Historical, redirected, saving and repealing clauses are not candidates. A repealed citing unit is not a candidate. The public status is `candidate`. A numbering fault that is in the committed Lean shard is `proven in Lean`, which means the extracted list matches the kernel, not that a court would call it a defect.

Every public row carries the sentence: candidate finding, AI-generated, not lawyer-reviewed.

```bash
uv run legiaudit detect corpus/releases/2026-12-17 --data-dir .local/phase4a --reports-dir reports/phase4a
```

That command marks a numbering fault `proven in Lean` when `lean/numbering-bodies.json` already lists it. `--emit-lean` regenerates that file and the Lean shard from the release, then marks the same faults.

Phase 4a.2 keeps the same gates. A finding id is the detector, the act, the citing eId, the span and the target, so a repeated row is one finding. `enacted_reference_defect_candidate` replaces `confirmed_enacted_defect`. An amending sentence is `amending_formula`. A citation is checked against the citing act only when the sentence names no outside instrument, or the citation itself says this decree, this law, this diploma or this regime. One matching corpus act is checked. Otherwise there is no finding. Inserted wording after `com a seguinte redação`, an `Artigo N.º` heading, and a republication annex are not checked against the citing act. A n.º glued onto the previous number (`2 -` after a full stop) counts as present. An article missing from the consolidation but named by an amendment relation is `consolidation_slip`. On the later sample, broken-reference precision is 0.9125 (95% Wilson 0.8302–0.957).

## Phase 4b: temporal, consolidation and stale candidates

Phase 4b does not edit the frozen release or the citation, blind or recall gates. Dates are computed against 2026-12-17, the release date, and that day is stored on the finding. `no dia seguinte` is publication plus one day. `N dias após` is publication plus N days. A period that runs until a date is spent only when the as-of day is after that date. Retroactive produção de efeitos is not a finding. A transitional row may still govern old cases.

Consolidation is checked only where the amending text states the operation (`passa a ter a seguinte redação` with a quoted `Artigo N.º`, `é aditado`, `é revogado`, `onde se lê`) and one relation names that article. Text is compared after folding accents and spacing. A later amendment of the same article is not reported as a failure of the earlier wording. The relations shard has no republicação verb, so that class is empty.

Stale rows use a short list of bodies whose extinction formula is in this corpus (`config/extinct_entities.yml`), a number of escudos or contos in an in-force article, and a citation of an act a relation repeals as a whole diploma when the broken-reference detector did not already flag that span.

The sample and the classes that miss 0.85 are in `docs/phase4b.md`. The date arithmetic, including two findings from this release, is proved in `lean/AuditoriaLegislativa/Temporal.lean`. That proof is that the extracted dates satisfy the arithmetic, not that a court would call the article a defect.
