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
