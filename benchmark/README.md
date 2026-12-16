# Citation benchmark (frozen)

Frozen on **16 December 2026** by owner Yousef Ebrahimi after a blind Grok 4.6 recheck. See [FREEZE.md](FREEZE.md) and [recheck/CORRECTIONS-APPLIED.md](recheck/CORRECTIONS-APPLIED.md).

The file was written before any citation parser existed. Do not regenerate it from parser output. Any later parser fix motivated by a failure on this set must be checked on held-out cases outside the frozen 200.

## What a case is

200 cases. 190 are citations. 10 are non-citations (journal names, a cadastral article, a road number) that must not become references.

Each case records:

- the act id, and the article and n.º the span sits in
- the exact span and its character offsets in that article chapeau or n.º text
- the expected structure, or `null` when the span is not a citation
- the expected v4 reference status, or `null` for a non-citation
- one hard-case tag
- `unit_sha256`, the sha256 of the text unit the offsets refer to

Offsets are into `article.text` when `source_number` is null, and into that n.º's `text` otherwise. `span` must equal `text[span_start:span_end]`.

## Size by tag

| Tag | Cases | What it is |
| --- | ---: | --- |
| internal_relative | 16 | artigo anterior/seguinte, presente artigo, n.º anterior, números anteriores, presente diploma/código |
| range_or_list | 14 | artigos 3.º a 7.º, artigos 10.º e 12.º, n.ºs 1 e 2, alíneas a) e b) |
| eu_act | 14 | directives and regulations |
| external_numbered | 14 | Lei n.º …, Decreto-Lei n.º …, and the same with an article |
| non_provision | 10 | not a provision: Diário da República, Boletim do Trabalho e Emprego, artigo matricial, EN222 |
| internal_article | 10 | artigo N.º of the same numbering body |
| repealed_target | 10 | a live citation whose target is revoked or suspended |
| alinea | 10 | an alínea on an article |
| regional_series | 10 | Decreto Legislativo Regional or Decreto Regulamentar Regional with /A or /M |
| approving_vs_annex | 10 | the article number is not in the speaker's numbering body (decree versus annex, or another annex) |
| code_by_name | 8 | Código / Estatuto / Constituição named and present in the corpus |
| ambiguous | 8 | more than one numbering body, or a n.º whose neighbour cannot be read |
| reference_redirection | 8 | remissões or referências that "se consideram feitas" / "entendem-se feitas" |
| nested | 8 | alínea + n.º + artigo in one span |
| lettered_article | 8 | artigo 12.º-A and lists that include a lettered article |
| external_named | 8 | a code or statute title that is not in the corpus (Código do IRC, Código da Estrada, …) |
| transitional_saving | 8 | a transitional or saving clause |
| repealing_clause | 8 | the citation is inside the clause that repeals, so the status is historical |
| regional_application | 8 | DLR 35/2006/M citing the national regime it adapts |
| quoted_amending | 6 | the span sits inside «…» amending text |
| spent_provision | 4 | a budget-year or sunset sentence |
| **total** | **200** | |

`pending_repeal` has **no case**. The prototype relations and the citation-sample relations were checked for a repeal or suspension whose `effective_date` is after 2026-12-16. None was found. A future year in the text (a tax rate until 2026 or 2028, a pluriannual frame until 2027) was tagged `spent_provision` when the sentence was a dated rule, not labelled as a pending repeal.

## Where the spans come from

The three prototype acts (Código do Trabalho, Código Penal, Código Civil) plus 25 consolidated acts collected with `legiaudit collect-citation-sample` into local storage. 27 of those 28 acts contribute at least one case. Portaria n.º 82/2025/2 is in the corpus and has no article tree: DRE labels the body "Ato" rather than "Artigo", so the normaliser did not emit articles. No case invents a span for it.

The extra acts, and why they were collected:

| Act | Why |
| --- | --- |
| Código de Processo Civil (Lei 41/2013) | Approving law versus annexed code, redirection, ranges |
| Código de Processo Penal (DL 78/87) | Pre-1991 decree-law |
| Código do Procedimento Administrativo (DL 4/2015) | Annexed code |
| Código dos Contratos Públicos (DL 18/2008) | Many annexes, directives, quoted text |
| Código das Sociedades Comerciais (DL 262/86) | Pre-1991 |
| Código do Registo Predial (DL 224/84) | Pre-1991, cadastral "artigo matricial" |
| Estatuto dos Benefícios Fiscais (DL 215/89) | Pre-1991, sunsets |
| Código do Notariado (DL 207/95) | Annexed code |
| Lei geral tributária (DL 398/98) | Cross-code citations |
| Lei 83/2017 | Directives and quoted amending articles |
| Lei 23/2007 | EU law in a national regime |
| Constituição (1976) | Pre-ELI, no act-level ELI on the record |
| DLR 6/2024/M | Madeira budget, /M |
| DLR 35/2006/M | Madeira decree that adapts a national regime |
| DLR 24/2022/M | Madeira /M |
| DLR 5/2023/A | Açores /A, redirection |
| DLR 54/2006/A | Açores /A |
| DRR 24/2000/A | Açores regulatory decree |
| Portaria 328/2024/1 | Series suffix /1 on the act number |
| Portaria 82/2025/2 | Series suffix /2; no article tree |
| Regulamento de Sinalização do Trânsito (DR 22-A/98) | Annexes |
| Estatuto das Estradas (Lei 34/2015) | Road numbers (EN, IC) and a redirection |
| Lei 52/2015 | Revocation and redirection |
| DL 44/2005 | Amending decree of the highway code, several annexes |
| OE 2025 (Lei 45-A/2024) | Budget-year rules |

No citing sentence in this corpus spells a series suffix `/1` or `/2`. The suffix is on the act record (`act_number` is `328/2024/1` for the cases taken from that portaria). `/A` and `/M` do appear inside spans.

## Sampling

Seed string: `auditoria-legislativa-citations-v4`.

For every article chapeau and every split n.º in the ingested acts, candidate spans were located and given a tag. The sample key is:

```text
sha256(seed + "\n" + act_id + "\n" + location_eid + "\n" + span)
```

`location_eid` is the n.º eId, or the article eId when the span is in the chapeau. Inside each tag, candidates are ordered by that hex digest. The draft takes the quota for the tag, with at most three cases from one act before the rest of the quota is filled from the overflow, and then adds one citation from any act that would otherwise be missing. The keys are stored on each case so the draw can be repeated.

This is the seed of the procedure. It is not yet a frozen sample. Replacing a case means editing `citations.jsonl` and recording the new sha256 in FREEZE.md.

Before any parser was written, thirteen selectors were corrected in the draft. On twelve spans the act's own number (`Lei n.º 32/2002`, `Decreto-Lei n.º 38/92`, and the same shape) had been stored as the provision n.º. On `b-078` the list `alíneas a) e b)` had been stored as a range, because the letter "a" was read as the range word. The spans and statuses were left as annotated.

## How a span was read

A citation span is the shortest phrase that names a provision, an act, or both. A date that follows the act number (`de 15 de março`) stays inside the span. Words after the title (`é aplicável aos lucros`) do not.

`structure.target_act` is one of:

- `this` — the citing act
- an ingested canonical id (`eli/...` or `pt:...`)
- `eu:dir/{n}/{year}/{CEE|CE|UE}` or `eu:reg/{n}/{year}`
- `named:{title}` when the title is not in the corpus
- `external:{type}/{number}/{region}` when the numbered act is not in the corpus
- `ambiguous` — quoted amending text, or more than one act

`numbering_body` is the body id inside that act (`dec`, `anx`, `anx_2`, …), or null when the citation names the act and not an article. For `this`, an unqualified article number uses the speaker's body when that body contains the article. If the number exists in exactly one other body, that body is used and the tag is `approving_vs_annex`. If it exists in several bodies and the sentence does not pick one, the status is `ambiguous`.

`relative` is set for artigo anterior/seguinte, presente/deste/neste artigo, n.º anterior/seguinte, números anteriores, and presente diploma/lei/código. The neighbour of "artigo anterior" is the previous article in the same numbering body, in document order, not "the number minus one".

`selectors` lists the articles, n.ºs and alíneas. A range is one selector with `article_end` or `number_end` or `alinea_end`. A list is several selectors. Letter suffixes (`12.º-A`) are `suffix`, not part of `article`.

Status, in the order used when a sentence does more than one job:

1. Inside «…», status `historical` and `target_act` `ambiguous`. The quoted number belongs to the act being amended.
2. A redirection formula (`consideram-se feitas`, `entendem-se feitas`) makes the citation `historical`, unless the target is an EU act, which stays `eu`.
3. `transitoriamente` or `mantém-se em vigor` makes it `historical`.
4. A repeal verb next to the span (`são revogados`, `é revogado`, `fica revogado`) makes it `historical`. That is a repealing clause, not a live citation of a dead article.
5. Otherwise the target is looked up in the ingested text. In force → `resolved`. Revoked or suspended → `repealed`. Act present, article absent → `missing`. Numbered act absent → `not_ingested`. Title absent → `external_named`. EU act → `eu`. More than one reading → `ambiguous`.

A target is `missing` only when the span has one reading and the article is not in that act. `pending_repeal` was not assigned.

Non-provisions are not citations: `Diário da República`, `Boletim do Trabalho e Emprego`, `artigo matricial`, `artigo da matriz`, `EN222`, `IC1`. The false-positive class "non-provision number" is applied here, before a span can count as a reference.

## Scoring (what the checker should measure)

Score only extracted references that overlap a benchmark span. Citations in text the benchmark did not mark are out of scope.

Overlap: `intersection / gold_length >= 0.70` and `intersection / prediction_length >= 0.45`, in the same text unit.

- **Recall**: positive cases matched / positive cases.
- **Precision**: matched positive cases / (matched positive cases + extractions whose best overlap is a non-citation, or whose overlap fails the threshold).
- **Structure**: exact JSON equality of `structure` on matched positive cases.
- **Status**: exact equality of `status` on matched positive cases.
- The same four numbers are reported per `hard_case_tag`.

Minimum before the checker is allowed to pass: precision ≥ 0.85, recall ≥ 0.80, structure ≥ 0.75, status ≥ 0.75. The thresholds are on the whole set, not on each tag. A tag with fewer than five positive cases is reported and not gated on its own.

## Freeze

[FREEZE.md](FREEZE.md) records the sha256 of `citations.jsonl`, `schema.json` and this README. A change to any of those files has to update FREEZE.md in the same commit. The status line is `FROZEN`. Do not retune the parser against this set: a fix motivated by a frozen-set failure has to be checked on held-out cases that are not in `citations.jsonl`.
