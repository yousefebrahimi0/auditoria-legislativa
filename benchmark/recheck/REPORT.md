# Blind second annotation of the PT-PT citation benchmark

Second annotator: **Grok 4.6**. Original draft: **Grok 4.7** in `benchmark/citations.jsonl` (not edited).

As-of date for force / repeal / spent: **16 December 2026**.

## Protocol

1. `scripts/build_blind_input.py` wrote `blind_input.jsonl` from `citations.jsonl`, keeping only identity, location, span, offsets, and surrounding article text from the normalised acts. Expected fields (`is_citation`, `structure`, `status`, `hard_case_tag`, `notes`/`unsure`, provenance) were stripped.
2. `scripts/annotate_blind_recheck.py` annotated every case from `blind_input.jsonl` and the legal sources only. Schema and README definitions were used; original answers, parser output and evaluation were not.
3. Only after `second_annotations.jsonl` was written were the original expected fields opened for this report.

`citations.jsonl` was unchanged at the time of this report. On 16 December 2026 the owner accepted the recommended corrections; they are applied in `citations.jsonl` and logged in [CORRECTIONS-APPLIED.md](CORRECTIONS-APPLIED.md).

## Agreement

| Measure | Matches | Rate |
| --- | ---: | ---: |
| Detection (`is_citation`) | 200 / 200 | **1.000** |
| Structure (exact JSON) | 148 / 200 | **0.740** |
| Status | 174 / 200 | **0.870** |
| Cohen's κ (status) | — | **0.832** |

Status observed agreement \(p_o = 0.870\); chance agreement \(p_e = 0.226\); \(\kappa = (p_o - p_e)/(1 - p_e) = 0.832\).

Detection never disagreed. 59 cases disagree on structure and/or status (26 status, 52 structure, 19 both). Eleven structure-only rows are the same regional-id spelling (`…/M/m` versus `…/m`); nine more are relative citations where the second annotator filled the neighbour into `selectors` and the original left those fields null.

### Per original `hard_case_tag`

| Tag | n | Detection | Structure | Status | Any disagree |
| --- | ---: | ---: | ---: | ---: | ---: |
| internal_relative | 16 | 1.000 | 0.375 | 0.875 | 10 |
| range_or_list | 14 | 1.000 | 0.929 | 1.000 | 1 |
| eu_act | 14 | 1.000 | 1.000 | 1.000 | 0 |
| external_numbered | 14 | 1.000 | 1.000 | 0.929 | 1 |
| non_provision | 10 | 1.000 | 1.000 | 1.000 | 0 |
| internal_article | 10 | 1.000 | 0.800 | 0.800 | 2 |
| repealed_target | 10 | 1.000 | 0.900 | 0.800 | 2 |
| alinea | 10 | 1.000 | 0.800 | 0.800 | 2 |
| regional_series | 10 | 1.000 | 0.000 | 1.000 | 10 |
| approving_vs_annex | 10 | 1.000 | 0.800 | 0.800 | 2 |
| code_by_name | 8 | 1.000 | 0.250 | 0.875 | 6 |
| ambiguous | 8 | 1.000 | 0.000 | 0.000 | 8 |
| reference_redirection | 8 | 1.000 | 0.750 | 0.750 | 4 |
| nested | 8 | 1.000 | 1.000 | 0.875 | 1 |
| lettered_article | 8 | 1.000 | 0.875 | 0.875 | 1 |
| external_named | 8 | 1.000 | 0.875 | 1.000 | 1 |
| transitional_saving | 8 | 1.000 | 0.875 | 0.750 | 3 |
| repealing_clause | 8 | 1.000 | 0.500 | 1.000 | 4 |
| regional_application | 8 | 1.000 | 1.000 | 1.000 | 0 |
| quoted_amending | 6 | 1.000 | 1.000 | 1.000 | 0 |
| spent_provision | 4 | 1.000 | 0.750 | 1.000 | 1 |

Perfect agreement on `non_provision`, `eu_act`, `quoted_amending` and `regional_application`. Every original `ambiguous` and every `regional_series` case disagrees (the latter only on the external-id spelling).

### Status confusion (original → second)

| n | Original | Second |
| ---: | --- | --- |
| 6 | ambiguous | resolved |
| 4 | historical | resolved |
| 2 | resolved | historical |
| 2 | ambiguous | not_ingested |
| 2 | resolved | eu |
| 2 | missing | resolved |
| 1 | repealed | eu |
| 1 | missing | ambiguous |
| 1 | resolved | external_named |
| 1 | repealed | resolved |
| 1 | missing | historical |
| 1 | resolved | ambiguous |
| 1 | not_ingested | historical |
| 1 | resolved | not_ingested |

## How the second annotator would correct the draft

Adopt the second annotation (or the recommended structure) on these **substantive** points. Leave `citations.jsonl` to the owner.

1. **Bare article numbers that the sentence attaches to another act.** Several spans are only `artigo 13.º` / `alínea a) do artigo 13.º` / `n.º 5 do artigo 83.º` / `artigo 23.º` / `artigos 37.º e 38.º` / `alínea b) do artigo 4.º`, and the original resolved them as `this`. The surrounding text names RGICSF, Regulamento (UE) 651/2014, Diretiva 2014/24/UE, Regulamento (UE) 2023/1113, Lei Orgânica n.º 2/2013, Lei n.º 8/75. Status should follow that named act (`external_named`, `eu`, `not_ingested`), not the citing diploma.
2. **Quoted amending headings.** `Artigo 7.º` inside `«…»` after “passa a ter a seguinte redação” is the amended act (DL 42-A/2016), status `historical`, `target_act` `ambiguous`. The same rule applies to `artigo 457.º do Código dos Contratos Públicos` sitting inside quoted redraft of DL 12/2004 (CCP `anx_2` art. 7).
3. **Repealing clauses.** `São revogados` / `É revogado` next to the span is `historical` even if the numbered act is not ingested (Lei n.º 35/2004). The object of the repeal is often another code (Código Comercial; CPP 1929 / DL 16489; CPC 1961 / DL 44129; Código do IRS art. 53 n.º 8), not `this`.
4. **`mantém-se em vigor` / redirection applied too widely.** `sem prejuízo do disposto no artigo 149.º` is a live pointer. `n.º 2 do artigo 28.º` is the provision that will replace a saved Portaria, not the saved rule. `sem prejuízo do disposto no n.º 5 do artigo 5.º` and `com exceção … n.os 6 e 7 do artigo 3.º` are exceptions to a redirection, not redirected references.
5. **Unsplit n.ºs that a human can still read.** Where `source_number` is null and the article text has `1.` then `2. … número anterior` / `número seguinte`, the neighbour is `resolved`, not `ambiguous`. Reserve `ambiguous` / `unverifiable_structure` for a n.º whose neighbour is not in the unit at all (b-021).
6. **`daquele diploma` / `do Código Civil`.** CT art. 335 `artigos 78.º, 79.º e 83.º daquele diploma` is the Código das Sociedades Comerciais. CPC `n.º 2 do artigo 2007.º do Código Civil` is the Civil Code, not a missing CPC article.
7. **Act-only names.** When the span names a code and no article, `numbering_body` is null (README). The original often stored `anx`.
8. **RABEES (b-159).** `artigos 19.º e 20.º-C do RABEES` is not OE 2025. Prefer `named:RABEES` / `external_named`. Original `missing` is safer than second `resolved`, but both `target_act: this` readings are wrong.

Keep the original on:

- **b-044** `presente artigo` inside EBF 66.º-B, which is repealed at article level.
- **b-118** `números anteriores` in Lei 23/2007 art. 40.º-D n.º 3: n.ºs 1 and 2 are in the same unit, so `resolved`.
- **b-192** Lei 83/2017 `artigos 43.º e 104.º`: art. 43 lives in `anx_4`, art. 104 in `anx_7`. One `numbering_body` cannot encode both; `ambiguous` is right.
- **Regional external ids** of the form `external:decreto-legislativo-regional/12/2002/M/m` (keep `/A` or `/M` in the number, then the region letter). That is the parser and README shape; the second annotator folded the suffix into `{region}` only.
- **Relative `selectors`:** leave article/n.º null and set `relative`. Do not pre-resolve the neighbour into the selector.

## Disagreements

`Who` is the second annotator's post-unblind judgement of the **gold** for that case. `original` = keep the draft; `second` = adopt the recheck; `split` = different fields; `both` = neither is a complete gold.

### Status disagreements (26)

#### b-002 — original `resolved` / second `historical` — **second**

- Original tag `code_by_name`; second `quoted_amending`.
- Location: CCP (DL 18/2008) `anx_2` art. 7 (amending annex, not the code annex).
- Span: `artigo 457.º do Código dos Contratos Públicos`.
- Text: `Os artigos 24.º, 29.º e 37.º do Decreto-Lei n.º 12/2004, de 9 de Janeiro, passam a ter a seguinte redacção:` then quoted alíneas including `p) As infracções previstas no artigo 457.º do Código dos Contratos Públicos…`.
- README rule 1: inside `«…»`, status `historical` and `target_act` `ambiguous`. The original resolved the number onto this diploma's `anx_5` art. 457.

#### b-005 — original `ambiguous` / second `not_ingested` — **second**

- Span: `artigo 2.º` in CCP art. 8.
- Text: `2 - O artigo 2.º dos Estatutos da Empresa de Gestão Partilhada de Recursos da Administração Pública, E. P. E., publicados em anexo ao Decreto-Lei n.º 25/2007, de 7 de Fevereiro, passa a ter a seguinte redacção:`.
- The sentence picks DL 25/2007 / GeRAP statutes. That act is not in the corpus → `not_ingested`, not `this`/`ambiguous`.

#### b-019 — original `repealed` / second `eu` — **second**

- Span: `n.º 5 do artigo 83.º` in CCP art. 454.º-A.
- Text: `para efeitos do disposto no n.º 5 do artigo 83.º da Diretiva n.º 2014/24/UE, do Parlamento Europeu e do Conselho, de 26 de fevereiro de 2014.`
- EU directive, not this code's repealed art. 83.º.

#### b-021 — original `missing` / second `ambiguous` — **second**

- Span: `número anterior` in CCP art. 49 (unit is n.º 1, which concatenates later n.ºs).
- Text: `9 - As referências mencionadas no número anterior só são autorizadas…`.
- README: `missing` only when the named article is absent from the act. An unreadable neighbour is `ambiguous` (or `unverifiable_structure`), not `missing`. Structure: keep original empty selectors + `previous_number`.

#### b-035 — original `resolved` / second `external_named` — **second**

- Span: `artigo 13.º` in EBF art. 27 n.º 2.
- Text: `tal como esta é definida no artigo 13.º do Regime Geral das Instituições de Crédito e Sociedades Financeiras, aprovado pelo Decreto-Lei n.º 298/92, de 31 de Dezembro`.
- RGICSF is not in the corpus.

#### b-038 — original `resolved` / second `eu` — **second**

- Span: `alínea a) do artigo 13.º` in EBF art. 36.º-A n.º 8.
- Text: `nos termos da alínea a) do artigo 13.º do mesmo Regulamento` after `Regulamento (UE) n.º 651/2014`.

#### b-044 — original `repealed` / second `resolved` — **original**

- Span: `presente artigo` in EBF art. 66.º-B n.º 11.
- Text: `O valor do incentivo, calculado nos termos do presente artigo, pode ser atribuído…`.
- Art. 66.º-B is `repealed` at article level in the normalised tree. The relative target is that article, so status `repealed`. The second annotator treated a self-reference inside surviving n.º text as `resolved`.

#### b-047 — original `ambiguous` / second `resolved` — **second**

- Span: `número anterior` in EBF (approving decree) art. 11, `source_number` null.
- Text: `2 - As alterações introduzidas pelo número anterior produzem efeitos desde 1 de Janeiro de 1989.` after a n.º 1.
- Original unsure: “The n.º is not split out of the article text, so the neighbour is unclear.” The neighbour is n.º 1 in the same unit. Status `resolved`. Encoding: empty selectors + `previous_number` (original shape).

#### b-050 — original `historical` / second `resolved` — **second**

- Span: `artigo 149.º` in Código do Registo Predial art. 92 n.º 9.
- Text: `Sem prejuízo do disposto no artigo 149.º, as inscrições referidas na alínea d) do n.º 2 mantêm-se em vigor na pendência de recurso…`.
- `mantêm-se em vigor` applies to the inscriptions, not to art. 149.º. Art. 149.º is in force. A live “sem prejuízo” pointer is `resolved`.

#### b-068, b-069, b-071 — original `ambiguous` / second `resolved` — **second**

Same pattern as b-047, Código Civil arts. 1715, 1795, 2217 (chapeau contains n.º 1 then n.º 2 `número anterior`). Neighbour is readable.

#### b-097 — original `historical` / second `resolved` — **second**

- Span: `n.º 2 do artigo 28.º` in DLR 5/2023/A art. 44 n.º 2.
- Text: `Até à publicação da regulamentação referida no n.º 2 do artigo 28.º, mantém-se em vigor a Portaria n.º 89/2012, de 17 de agosto, na sua redação atual.`
- What is saved is the Portaria. Art. 28 n.º 2 is the live hook for the future regulation. Art. 28 is in force in `anx_3`.

#### b-099 — original `missing` / second `historical` — **split** (status: second; target: both incomplete)

- Span: `alínea d) do n.º 3 do artigo 62.º` in DLR 5/2023/A art. 45 (norma revogatória).
- Text: `São revogados: … b) A alínea d) do n.º 3 do artigo 62.º e os artigos 94.º, 96.º e 98.º do Decreto Legislativo Regional n.º 12/2005/A, de 16 de junho…`.
- Repeal verb → `historical`. There is no art. 62 in *this* DLR, so original `missing` looked in the wrong act. Gold structure should be `external:decreto-legislativo-regional/12/2005/A/a`, not `this`. Neither annotation stored that id.

#### b-110 — original `ambiguous` / second `not_ingested` — **second**

- Span: `artigos 37.º e 38.º` in DLR 6/2024/M art. 8.
- Text: `Nos termos dos artigos 37.º e 38.º da Lei Orgânica n.º 2/2013, de 2 de setembro…`.
- Named numbered act, not ingested.

#### b-118 — original `resolved` / second `ambiguous` — **original**

- Span: `números anteriores` in Lei 23/2007 art. 40.º-D n.º 1 unit (text concatenates n.ºs 1–4).
- Text: `3 - Durante o período referido nos números anteriores, as autoridades competentes asseguram a execução da decisão de regresso.`
- n.ºs 1 and 2 are in the same unit. Original `resolved` + `previous_numbers` with empty selectors is right. Second over-fired “cannot read neighbour”.

#### b-132 — original `missing` / second `resolved` — **second**

- Span: `n.º 2 do artigo 2007.º` in CPC (Lei 41/2013) art. 387.
- Text: `sem prejuízo do disposto no n.º 2 do artigo 2007.º do Código Civil.`
- Código Civil is in the corpus (`eli/dec-lei/47344/1966/p`); art. 2007 is in force. Original looked in the CPC (`this`) and marked `missing`.

#### b-139 — original `historical` / second `resolved` — **second**

- Span: `n.º 5 do artigo 5.º` in CPC approving decree art. 2 n.º 2.
- Text: `…consideram-se feitas ao juiz singular, com as necessárias adaptações, sem prejuízo do disposto no n.º 5 do artigo 5.º.`
- The redirected references are those to the tribunal coletivo. The span is the exception. Live provision → `resolved`.

#### b-141 — original `resolved` / second `historical` — **second**

- Span: `Artigo 7.º` in OE 2025 art. 325.
- Text: `O artigo 7.º do Decreto-Lei n.º 42-A/2016, de 12 de agosto, que cria o Fundo Ambiental, passa a ter a seguinte redação: / «Artigo 7.º`.
- Quoted heading of the amended decree. Original resolved it onto this OE annex art. 7 (`Transferências orçamentais`), which is a different provision.

#### b-151 — original `historical` / second `resolved` — **second**

- Span: `n.os 6 e 7 do artigo 3.º` in OE 2025 art. 112.
- Text: `Todas as referências ao ano de 2015 consideram-se feitas ao ano de 2025, com exceção das que constam do n.º 1 do anexo i a que se referem os n.os 6 e 7 do artigo 3.º do regime;`
- The span is the exception to the year-redirection, not a redirected reference.

#### b-159 — original `missing` / second `resolved` — **both**

- Span: `artigos 19.º e 20.º-C` in OE 2025 art. 193 n.º 2.
- Text: `…previstos nos artigos 19.º e 20.º-C do RABEES, respetivamente…`.
- RABEES is not this budget law (OE art. 19 is “Atualização extraordinária do preço dos contratos…”; there is no 20.º-C). Gold: `named:RABEES` (or the official title), `external_named`. Original `missing`/`this`/`anx_9` is the less harmful of the two wrong `this` readings.

#### b-177 — original `not_ingested` / second `historical` — **second**

- Span: `Lei n.º 35/2004, de 29 de Julho` in Código do Trabalho art. 12 n.º 1.
- Text: `São revogados: … b) A Lei n.º 35/2004, de 29 de Julho, na redacção dada pela Lei n.º 9/2006…`.
- README rule 4: repeal verb next to the span → `historical`. Structure (external lei/35/2004/p) already agreed.

#### b-182 — original `resolved` / second `eu` — **second**

- Span: `artigo 23.º` in Lei 83/2017 art. 169.º-A.
- Text: `em violação do disposto no artigo 23.º do Regulamento (UE) 2023/1113, com as especificações constantes do artigo 150.º-A da presente lei`.
- Original used this law's `anx_4` art. 23.

#### b-192 — original `ambiguous` / second `resolved` — **original**

- Span: `artigos 43.º e 104.º` in Lei 83/2017 art. 114 n.º 1.
- Text: `comunicações de suspeitas efetuadas ao abrigo dos artigos 43.º e 104.º`.
- Art. 43 exists only in `anx_4`; art. 104 only in `anx_7`. The schema has a single `numbering_body`. Second's `anx_8` is the *citing* article's body. `ambiguous` is the honest encoding.

#### b-198 — original `ambiguous` / second `resolved` — **second**

- Span: `número seguinte` in Constituição art. 290.
- Text: `1. As leis constitucionais posteriores a 25 de Abril de 1974 não ressalvadas neste capítulo são consideradas leis ordinárias, sem prejuízo do disposto no número seguinte. / 2. O direito ordinário anterior…`.
- n.º 2 is in the same article text.

#### b-200 — original `resolved` / second `not_ingested` — **second**

- Span: `alínea b) do artigo 4.º` in Constituição art. 292.
- Text: `1. Mantém-se em vigor a Lei n.º 8/75, de 25 de Julho… / 2. A lei poderá precisar as tipificações criminais constantes do n.º 2 do artigo 2.º, do artigo 3.º, da alínea b) do artigo 4.º e do artigo 5.º do diploma referido no número anterior.`
- Constituição art. 4 is citizenship. The alínea is Lei n.º 8/75.

### Structure-only disagreements (33)

Grouped. Individual rows that are not mechanical are called out.

#### Regional `/A` `/M` spelling (10 cases) — **original**

`b-045`, `b-085`, `b-087`, `b-098`, `b-102`, `b-103`, `b-104`, `b-105`, `b-106`, `b-109`, `b-146` (11 including b-106 transitional). Original `external:decreto-legislativo-regional/12/2002/M/m`; second `…/12/2002/m`. README `external:{type}/{number}/{region}` keeps the series letter in the number. Status already agreed (`not_ingested` or `historical`).

#### Relative neighbour pre-resolved into selectors (11 cases) — **original** (encoding)

`b-031`, `b-052`, `b-053`, `b-076`, `b-080`, `b-107`, `b-108`, `b-173`, `b-194`, plus the relative rows also in the status table. Original: `relative` set, selector article/number null. Second filled the neighbour. The relative flag is the structure; resolving the neighbour is lookup.

#### Act-only `numbering_body: anx` vs `null` — **second**

`b-007` `Código dos Contratos Públicos` (redirection, `this`), `b-043` CSC by name, `b-051` Código do Registo Predial, `b-063` CPA, `b-084` `presente Código`, `b-129` Estatuto das Estradas, `b-147` CCP by name. README: `numbering_body` is null when the citation names the act and not an article.

#### b-057 — **second**

Span `artigos 21.º a 23.º` in CSC approving decree art. 3: `É revogada toda a legislação… a) Os artigos 21.º a 23.º e 104.º a 206.º do Código Comercial`. Original `this`/`anx`. Second `named:Código Comercial`. Status both `historical`.

#### b-059 — **second**

Span `n.º 3 do artigo 169.º do Código de Procedimento`. Original `named:Código de Procedimento`; second `named:Código de Procedimento e de Processo Tributário`. The official title is the longer one (CPPT). Status both `external_named`.

#### b-083 — **second**

Span `Código de Processo Penal` in DL 78/87 art. 2: `É revogado o Código de Processo Penal aprovado pelo Decreto-Lei n.º 16489, de 15 de Fevereiro de 1929`. Original `this` (the 1987 code). Second `external:decreto-lei/16489/p`. Status both `historical`.

#### b-140 — **second**

Span `Código de Processo Civil` in Lei 41/2013 art. 4: `São revogados: a) O Decreto-Lei n.º 44 129, de 28 de dezembro de 1961, que procedeu à aprovação do Código de Processo Civil`. Original `this` (the 2013 code). Second `external:decreto-lei/44129/p`. Status both `historical`.

#### b-145 — **second**

Span `n.º 8 do artigo 53.º` in OE 2025 art. 334: `São revogados: a) … o n.º 8 do artigo 53.º … do Código do IRS`. Original `this`/`anx_3`. Second `named:Código do IRS`. Status both `historical`.

#### b-169 — **second**

Span `artigos 78.º, 79.º e 83.º` in Código do Trabalho art. 335: `desde que se verifiquem os pressupostos dos artigos 78.º, 79.º e 83.º daquele diploma` after `artigo 83.º do Código das Sociedades Comerciais`. Original `this` (CT). Second `eli/dec-lei/262/1986/p`. CSC 78, 79 and 83 are in force. Status both `resolved`.

## Second-annotator unsure flags (kept on `second_annotations.jsonl`)

Eight cases were flagged during the blind pass. After comparison: b-021 and b-118 remain the hard neighbour-split cases; b-151's exception-to-redirection reading is the one recommended above; b-005/b-200 attach the bare article to the named other act; b-140 names the old code.

## Files

| Path | Role |
| --- | --- |
| `benchmark/recheck/blind_input.jsonl` | 200 stripped cases + surrounding text |
| `benchmark/recheck/second_annotations.jsonl` | Independent gold, provenance `AI-annotated (Grok 4.6), independent blind recheck` |
| `benchmark/recheck/corpus_index.json` | Act inventory used while annotating |
| `scripts/build_blind_input.py` | Builder |
| `scripts/annotate_blind_recheck.py` | Blind annotator (not the citation parser) |
| `tests/test_recheck.py` | Files exist; second annotations validate against `schema.json` |
