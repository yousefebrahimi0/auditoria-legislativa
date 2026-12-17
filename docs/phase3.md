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

On the frozen set, precision and recall stay 0.9895. Structure moves from 0.8032 to 0.8298 and status from 0.8670 to 0.8830. The movement is in two strata only: `internal_relative` structure 0.875 to 1.0, and `repealed_target` structure 0.6667 to 1.0 and status 0.5556 to 0.8889. The parser changes that were checked on `benchmark/heldout/targeted.jsonl` are singular `artigo anterior`, an alínea kept on `número anterior`, and treating `de`/`do`/`da`/`dos`/`das` as the same title particle. The particle change did not move the frozen scores (`code_by_name` structure stayed 0.375). None of these changes was chosen by editing the frozen file or by looking at the blind set.

`benchmark/heldout/blind.jsonl` is a separate draw. Inside each parser kind, it keeps the five lowest `sha256(seed + act id + source eid + span start)` citation spans from the full-corpus parse, plus one non-citation window from the first unit of each kind. Seed: `auditoria-legislativa-phase3-blind-v1`. Each span was read against the act text. The parser was not changed to fit those labels. `reports/phase3/blind-baseline.json` is the score of the current parser on that set. The Phase 3 CI job fails if a later score drops below it.

Because the citation rows are spans the parser already emitted, precision and recall on this draw mostly say whether those spans are real citations and whether the non-citation windows are quiet. Structure and status are where the misses show.

Misses recorded on the blind set, and left for a later phase:

- A following act name is cut off, so `artigo 11.º` of Decreto-Lei n.º 64/2007 is resolved inside the citing act.
- A code or statute title is cut at a short prefix (`Código de Processo`, `Estatuto do Pessoal Dirigente dos Serviços`), so an act that is in the corpus stays `external_named`.
- `alíneas a) a d), h) e i)` keeps only the range a–d.
- A range that ends on a suffixed article (`artigos 30.º a 33.º-A`) drops the suffix.
- `número anterior` and `números anteriores` inside an article the consolidation marks repealed are labelled `resolved`.

## Ambiguous citations

Of the 18,662 citations labelled `ambiguous` on the full release, 17,285 point at the citing act or at a title/number that matches more than one act. The other 1,377 point at an act that was identified, but the article number is not unique inside it. The causes, which add up to 18,662, are:

1. 10,939: the cited article number exists in more than one numbering body.
2. 2,773: a list or a range resolves across numbering bodies, or one of its articles does.
3. 2,076: the act number or the folded title matches more than one corpus act.
4. 1,517: `artigo anterior` or `artigo seguinte` lands on an article number that exists in more than one numbering body.
5. 1,357: `número anterior` (or the plural) is cited from text that is not a split n.º, so there is no neighbour to check.

Phase 4 has to decide which numbering body a bare article number means. This phase does not.
