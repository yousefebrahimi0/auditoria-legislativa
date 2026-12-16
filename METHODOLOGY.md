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
