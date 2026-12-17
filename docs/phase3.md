# Phase 3: parsing and citation resolution

The command reads one frozen release and writes the parse outside git.

```bash
uv run legiaudit parse-corpus corpus/releases/2026-12-17 \
  --data-dir .local/phase3 \
  --with-benchmark \
  --summary reports/phase3/summary.json.xz
```

`SHA256SUMS` is verified first. The release directory is not modified. `--subset ci` keeps the acts selected by `sha256("legiaudit-phase3-ci-v1\n" + canonical_id)` modulo 300. `--limit N` keeps the first N selected ids in alphabetical order.

## Outputs

| File | What it is |
| --- | --- |
| `trees.jsonl.zst` | One tree per act. Nodes point at `parent_eId`. |
| `citations.jsonl.zst` | One citation per line, with status, structure and target id. |
| `relations.jsonl.zst` | Each relation's source id, resolved to a canonical id when the corpus has exactly one match. |
| `summary.json` | Counts by status, kind, region and act type, the resolution rate, and the top unresolved targets. |
| `MANIFEST.json` | sha256 of the three outputs and of `SHA256SUMS` and `RELEASE.json`. |

The committed copy of the counts is `reports/phase3/summary.json.xz`. The three JSONL files are not committed.

## Identifiers

A division id is the stored `division_eid_base` value (`dec__livro_I`, and `__2` when the base repeats). An article id is `anx__art_12` or `anx__art_12-A`. A n.º id is `anx__art_12__num_2`. An alínea is `anx__art_12__num_2__al_b`. A subalínea is that id plus `__sub_i`.

Alíneas are split only from a list that starts at `a)` and does not skip a letter. A list that breaks is left as text on the parent. Subalíneas are the roman lines `i)`, `ii)`, `iii)` under the current alínea.

## Statuses

The ten statuses are the ones in the data model: `resolved`, `missing`, `repealed`, `pending_repeal`, `ambiguous`, `historical`, `eu`, `external_named`, `not_ingested`, `unverifiable_structure`.

`resolution_rate` is `(resolved + repealed + pending_repeal) / citations`. A repealed target is counted as resolved to a real provision. `pending_repeal` is used only when the provision is still in force and a repeal or suspension takes effect after `RELEASE.json`'s `release_date`.

`top_unresolved` lists named codes, numbered acts and canonical ids. Citations that point at the citing act (`this`) or that the parser only marked `ambiguous` are counted in `internal_unresolved_by_status` instead, because those labels are not target names.

A relation source is `not_ingested` when the amending act is not one of the 6,099 acts in the release. Portarias, rectifications and other types outside the five act types account for most of those. `relations_not_ingested_by_slug` is that breakdown.

A relation source is `resolved` when the diploma id matches one act, or the type and number match one act. The two consolidations of Decreto Regulamentar n.º 31/83 stay distinct: `eli/decregul/31/1983/p` and `eli/decregul/31/1983/p~dr297783`. A source that names the number and not the diploma id is `ambiguous`. A numbered act that is not in the release is `not_ingested`.

## Benchmark

`benchmark/citations.jsonl` is frozen. Do not edit it. `reports/phase3/benchmark-baseline.json` is the score before the Phase 3 parser changes. `reports/phase3/benchmark-after.json` is the score after those changes. The gate fails when a score drops below the baseline.

`benchmark/heldout/` is a separate hand-checked set. Parser changes that the frozen set motivated have to be checked there, not by editing the frozen file.
