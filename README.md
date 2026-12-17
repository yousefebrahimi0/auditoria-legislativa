# Auditoria Legislativa

Independent audit of Portuguese law (national, and the Açores and Madeira decrees published in the Diário da República) for broken references, numbering errors, temporal mistakes, logical defects and editorial defects.

This is not legal advice and it is not an official text. The electronic edition of the Diário da República is the authentic source. A defect in a DRE consolidation can be a consolidation slip rather than a defect in the enacted text.

**Status: Phase 4b.** The frozen corpus release, the citation parser and candidate detectors (broken references, numbering, temporal, consolidation and stale provisions) are in place. Detector output is a candidate, AI-generated, and not lawyer-reviewed. See [docs/phase4b.md](docs/phase4b.md).

## What is in the prototype

Three current consolidated acts:

- Código do Trabalho (Lei n.º 7/2009)
- Código Penal (Decreto-Lei n.º 48/95)
- Código Civil (Decreto-Lei n.º 47344/66)

Counts are in [`reports/prototype-3acts.json`](reports/prototype-3acts.json). Only findings with status `published` are headline numbers. Phase 4a candidates are in [`reports/phase4a/`](reports/phase4a/). Phase 4b candidates are in [`reports/phase4b/`](reports/phase4b/). They are not published.

## What to trust

Nothing here is a reviewed legal finding. Lean proves that a declared numbering-fault list matches the extracted model. It does not prove that the law is wrong, and it does not prove that the parser read the official text correctly. See [METHODOLOGY.md](METHODOLOGY.md).

## Sources and terms

| Source | Role |
| --- | --- |
| Diário da República Eletrónico, INCM | Primary. Current consolidated texts and relations. |
| DR sitemaps on files.diariodarepublica.pt | Discovery. The consolidated sitemap lists the acts. Numbered siblings (`-2.xml` and on) are fetched when the index names them or when the host still serves them. |
| DR ELI (`data.dre.pt`) | Canonical ids from 1991. Not a data API. |
| PGD Lisboa | Compare only. Text is never stored. |
| Tribunal Constitucional website | Compare only. Text is never stored. FOG rulings are taken from the DR, where they are published. |

Details, rate limits and the compare-only flag are in [`config/sources.yml`](config/sources.yml). The owner confirmed with INCM, verbally on 16 December 2026, that a bulk download and reuse are permitted. See [docs/data-sources.md](docs/data-sources.md).

## Data model

Each act file is the current consolidated text: metadata, numbering bodies, divisions, articles and numbers. There is no point-in-time version history.

A diploma can hold more than one article sequence that starts at 1. The approving decree and the code in its annex are different numbering bodies, so `dec__art_1` and `anx__art_1` are different provisions.

Canonical ids use the ELI path when the consolidated record publishes one (`eli/lei/7/2009/p`, and `eli/dec-lei/47344/1966/p` for the Civil Code). The 1966 publication ELI, without `/cons/`, still redirects to the DRE error page. If a record has no ELI, the id is `pt:{type}:{number}:{year}:dr{id}`.

Relations cover amendments, rectifications (retificação), republications (republicação), repeals with effective dates, suspensions, DRE amendment notes, and Constitutional Court rulings with força obrigatória geral. Each snapshot records the DRE `versionToken` and the sitemap `lastmod`.

Reference statuses (`resolved`, `missing`, `repealed`, `pending_repeal`, `ambiguous`, `historical`, `eu`, `external_named`, `not_ingested`, `unverifiable_structure`) are in the model. `legiaudit extract-citations` fills them. The draft benchmark in `benchmark/` is not frozen; see [benchmark/README.md](benchmark/README.md).

## Storage

The repository holds compressed normalised JSON (`.json.zst`), relations, manifests and docs. Raw responses go to object storage, never to git. Git LFS is not used.

- Local backend: `.local/storage` (or `LEGIAUDIT_STORAGE_DIR`). This is what tests and CI use.
- Cloudflare R2 backend: used only when `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` and `R2_BUCKET` are all set. The bucket is `auditoria-legislativa` (location ENAM). The endpoint is `https://<account id>.r2.cloudflarestorage.com`. No credential belongs in the repo.

`legiaudit fetch-raw <sha256|prototype-3acts>` reads the manifest and checks sha256.

To turn real R2 uploads on, the owner needs to:

1. In the Cloudflare dashboard, create an R2 API token that can read and write objects in the bucket `auditoria-legislativa`.
2. Copy the Cloudflare account id.
3. Add four GitHub Actions secrets on this repository: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET` (`auditoria-legislativa`).
4. For a local upload, export the same four variables and run `uv run legiaudit collect-prototype`.

The prototype raw bytes collected in development are not in git. Populating R2 means running that command in an environment where the four variables are set. Until then the manifest names the keys, and the normalised corpus in `data/` is what the repository contains.

## Reproduce

```bash
uv sync --locked
uv run legiaudit validate
uv run pytest
# live collection (about one request per second; writes .local/storage and data/)
uv run legiaudit collect-prototype
# Lean, from the frozen corpus hash only
cd lean && lake build
python3 ../scripts/check_lean.py --all
```

## Full corpus

`legiaudit collect-full` discovers every current consolidated act (national, Açores and Madeira) and fetches the latest text, keeping retificação, republicação and amendment relations. It does not write the committed samples (`prototype-3acts`, `citation-sample`, `contract-gate`) and it does not write normalised JSON into `data/` unless you point `--output-normalized-dir` there, which the command refuses.

Raw bytes go to `LEGIAUDIT_STORAGE_DIR` when that variable is set, otherwise to `<data-dir>/raw`. Checkpoints, per-act progress, logs and the coverage report live under `--data-dir` (default `<repo>/.local/full`, which is gitignored). The normalised corpus defaults to `<data-dir>/normalized`.

The crawl is polite: at most one request per second per host, the identifying User-Agent, and retries with backoff on HTTP 429, 5xx and network errors. A failed act is recorded and the crawl continues. After each act the contract check runs, and the crawl stops once failing acts exceed 5% with at least 20 acts checked. SIGINT and SIGTERM finish the current act and save progress. The next run skips acts marked done. `--retry-failed` fetches the failed ones again.

CI does not run this command. On the machine that will hold the corpus:

```bash
LEGIAUDIT_STORAGE_DIR=/workspace/auditoria-data/storage uv run legiaudit collect-full --data-dir /workspace/auditoria-data
```

Useful flags: `--corpus-tag` (default `full-corpus`), `--limit N`, `--resume` / `--no-resume`, `--retry-failed`, `--output-normalized-dir`. Coverage without fetching:

```bash
uv run legiaudit crawl-status --data-dir /workspace/auditoria-data
```

A short smoke test is `uv run legiaudit collect-full --data-dir /tmp/legiaudit-smoke --limit 5`.

After a parser fix, rebuild the normalised files from the stored raw responses and re-check the contracts. Neither command contacts DRE:

```bash
uv run legiaudit renormalize --data-dir /workspace/auditoria-data
uv run legiaudit check-contracts --data-dir /workspace/auditoria-data
```

`check-contracts` without `--data-dir` still checks the committed sample. See [docs/data-sources.md](docs/data-sources.md) for the canonical-id collision rule.

## Corpus releases

Frozen releases live under `corpus/releases/<date>/`. Each directory has `RELEASE.json`, `SHA256SUMS` and `tar.xz` shards. Check one, with no network access, by reading the hashes from that directory:

```bash
uv run legiaudit verify-release corpus/releases/2026-12-17
```

## Layout

```
config/          sources, scope, act types, taxonomy, storage (no secrets)
src/legiaudit/   model, storage, DRE client, normaliser, relations, CLI
schemas/         JSON Schema generated from the model
data/            normalised .json.zst, relations, manifests
corpus/releases/ frozen full-corpus releases, checked by verify-release
lean/            Lake project, kernel, one generated shard
reports/         prototype counts
tests/           offline tests, including the compare-only lint
```

## Licences

Code is Apache-2.0 ([LICENSE](LICENSE)). The dataset and findings are CC BY 4.0 ([LICENSE-DATA](LICENSE-DATA)).

Any use, including the press, must credit Yousef Ebrahimi and link to this repository, in any reasonable manner. Suggested line:

> Source: Auditoria Legislativa by Yousef Ebrahimi, https://github.com/yousefebrahimi0/auditoria-legislativa (CC BY 4.0)

Official legislative texts are not copyrighted in Portugal (Código do Direito de Autor e dos Direitos Conexos, art. 8.º). The attribution applies to this project's dataset, annotations and findings.

## Phase 3

`legiaudit parse-corpus` reads a frozen release, checks `SHA256SUMS`, and writes article trees, citations and resolved relations outside git. The committed counts are in [`reports/phase3/`](reports/phase3/). The method is in [METHODOLOGY.md](METHODOLOGY.md) and [docs/phase3.md](docs/phase3.md).

```bash
uv run legiaudit parse-corpus corpus/releases/2026-12-17 --data-dir .local/phase3 --with-benchmark
```

## Corrections

See [CORRECTIONS.md](CORRECTIONS.md) for finding statuses, the v4 false-positive taxonomy and the log of changes to published numbers. To report a wrong verdict once findings exist, open an issue with the canonical id, the quoted text and the status you think is right.

## Related work

These projects were read for ideas. No code and no data are copied from them.

- [leis-portugal](https://github.com/joaobarrosodev/leis-portugal) (joaobarrosodev) is a corpus and retrieval project, not an auditor.
- [portugalean](https://github.com/microchipgnu/portugalean) (microchipgnu) checks cross-references in DRE consolidated legislation with Lean.
- [pt_lean](https://github.com/luistodobom/pt_lean) (luistodobom) is a citation-graph linter plus a partial formalisation of substantive rules.

The audit is inspired by [lean-ch-law](https://github.com/swissspidy/lean-ch-law).

## Assumptions made in Phase 2

- DRE has no public API. The client posts to the OutSystems screen services the consolidated page uses, and reads API versions from the current scripts.
- Article numbers (`1 - …`) are split only when they form a sequence that starts at 1 with no gaps. Otherwise the text stays on the article. Alíneas are not split yet.
- DRE `VersaoEstadoId` 6 is treated as in force, 4 as repealed and 2 as suspended, from the Labour Code timeline (revogações versus suspensões). Other ids stay `unknown`. The raw id is kept.
- Relation verbs DRE emits beyond the core set are stored as `suspends`, `amendment_note` and `entry_into_force` instead of being folded into repeals.
- A modifying act's canonical id is `pt:{type}:{number}:dr{id}` until that act is itself ingested. ELI is not invented for it.
- The Lean shard is the Código do Trabalho. It builds only from the sha256 of `data/manifests/prototype-3acts.jsonl`. `decide` proves the fault list is empty. It is not used to recompute the length of the 615-element article list, which exceeds Lean's recursion limit; that count is locked in `lean/shard_meta.json` and checked in Python.
- A direct child of the diploma that is not the signature or the preamble is its own numbering body. The Labour Code and the Civil Code use the label `Anexo`. The Penal Code uses the heading `CÓDIGO PENAL` for the same role, and the text of artigo 1.º says the code is published in annex.
- Republicação annexes are compared when a relation or a division title says so. None of the three timelines used a `Republica` verb. Retificações are present. The approving-decree versus annex check still runs.
- Act names are taken from the approving sentence (`É aprovado o …`) or, failing that, from a leading `O Código …` in artigo 1.º of the decree.
- Sitemap `lastmod` values are stored as published. On the consolidated sitemap they are often a single bulk date, not the consolidation date. `consolidation_date` from DRE is stored separately.
- A partial set of `R2_*` variables is an error. All four, or none.
- After each act the collector writes `.local/checkpoints/prototype-3acts.json`. A later run with the same DRE `versionToken` reuses those stored responses. A new token, or a missing object, fetches the act again. The sitemap is still requested on every run.
