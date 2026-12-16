# Corrections applied to the citation benchmark

Owner Yousef Ebrahimi accepted the blind Grok 4.6 recheck recommendations on **16 December 2026**.
Applied on branch `cursor/citation-benchmark-recheck-4a3a` (PR #3).

**36 cases changed.** Unchanged cases kept the original structure and status (including b-044, b-118, b-192, all regional `…/M/m` / `…/A/a` ids, and empty selectors on relative citations).

Provenance on changed cases:

`AI-annotated (Grok 4.7), blind re-checked (Grok 4.6), corrected, frozen by owner 2026-12-16`

Provenance on unchanged cases:

`AI-annotated (Grok 4.7), blind re-checked (Grok 4.6), frozen by owner 2026-12-16`

Parser scores against this gold, **without parser changes** (CI thresholds still 0.85 / 0.80 / 0.75 / 0.75; they still pass):

| Measure | Before freeze | After freeze |
| --- | ---: | ---: |
| Precision | 0.9895 | 0.9895 |
| Recall | 0.9895 | 0.9895 |
| Structure | 0.8670 | 0.8032 |
| Status | 0.9096 | 0.8670 |

Structure and status fell because the gold moved (quoted EU/external targets, repeal objects, act-only `numbering_body` null). Detection did not move. Thresholds were not lowered.

Each entry records the old value, the new value, and the reason.

## b-002

- **Tag:** `code_by_name`
- **Span:** `artigo 457.º do Código dos Contratos Públicos`
- **Old status:** `resolved`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": "anx_5",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "457",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "457",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "ambiguous"
}
```

- **Reason:** Quoted amending text inside «…» of DL 12/2004 redraft (CCP anx_2 art. 7). README rule 1: historical + target_act ambiguous, not this code's art. 457.

## b-005

- **Tag:** `ambiguous`
- **Span:** `artigo 2.º`
- **Old status:** `ambiguous`
- **New status:** `not_ingested`
- **Old structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "2",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "2",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "external:decreto-lei/25/2007/p"
}
```

- **Reason:** Span artigo 2.º is of the GeRAP statutes annexed to Decreto-Lei n.º 25/2007, not this diploma.

## b-007

- **Tag:** `reference_redirection`
- **Span:** `Código dos Contratos Públicos`
- **Old status:** `historical`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **Reason:** Act-only name Código dos Contratos Públicos: numbering_body is null when no article is named.

## b-019

- **Tag:** `repealed_target`
- **Span:** `n.º 5 do artigo 83.º`
- **Old status:** `repealed`
- **New status:** `eu`
- **Old structure:**

```json
{
  "numbering_body": "anx_5",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "83",
      "article_end": null,
      "number": "5",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "83",
      "article_end": null,
      "number": "5",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "eu:dir/2014/24/UE"
}
```

- **Reason:** n.º 5 do artigo 83.º da Diretiva n.º 2014/24/UE, not this code's repealed art. 83.

## b-021

- **Tag:** `internal_relative`
- **Span:** `número anterior`
- **Old status:** `missing`
- **New status:** `ambiguous`
- **Old structure:**

```json
{
  "numbering_body": "anx_5",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx_5",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** Neighbour n.º cannot be read from the split article tree. missing is only for an absent article; status is ambiguous. Relative selectors left empty.

## b-035

- **Tag:** `internal_article`
- **Span:** `artigo 13.º`
- **Old status:** `resolved`
- **New status:** `external_named`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "13",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "13",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "named:Regime Geral das Instituições de Crédito e Sociedades Financeiras"
}
```

- **Reason:** artigo 13.º do Regime Geral das Instituições de Crédito e Sociedades Financeiras (DL 298/92), not in the corpus.

## b-038

- **Tag:** `alinea`
- **Span:** `alínea a) do artigo 13.º`
- **Old status:** `resolved`
- **New status:** `eu`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": "a",
      "alinea_end": null,
      "article": "13",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": "a",
      "alinea_end": null,
      "article": "13",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "eu:reg/651/2014"
}
```

- **Reason:** alínea a) do artigo 13.º do mesmo Regulamento after Regulamento (UE) n.º 651/2014.

## b-043

- **Tag:** `code_by_name`
- **Span:** `Código das Sociedades Comerciais`
- **Old status:** `resolved`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [],
  "target_act": "eli/dec-lei/262/1986/p"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "eli/dec-lei/262/1986/p"
}
```

- **Reason:** Act-only name Código das Sociedades Comerciais: numbering_body null.

## b-047

- **Tag:** `ambiguous`
- **Span:** `número anterior`
- **Old status:** `ambiguous`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "dec",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "dec",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** Readable unsplit n.º: article text has n.º 1 then n.º 2 número anterior. Neighbour is n.º 1. Empty relative selectors kept.

## b-050

- **Tag:** `transitional_saving`
- **Span:** `artigo 149.º`
- **Old status:** `historical`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "149",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "149",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** sem prejuízo do disposto no artigo 149.º is a live pointer; mantêm-se em vigor applies to the inscriptions, not art. 149.

## b-051

- **Tag:** `code_by_name`
- **Span:** `Código do Registo Predial`
- **Old status:** `resolved`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **Reason:** Act-only name Código do Registo Predial: numbering_body null.

## b-057

- **Tag:** `repealing_clause`
- **Span:** `artigos 21.º a 23.º`
- **Old status:** `historical`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "21",
      "article_end": "23",
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "21",
      "article_end": "23",
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "named:Código Comercial"
}
```

- **Reason:** Repeal of artigos 21.º a 23.º do Código Comercial, not this Código das Sociedades Comerciais.

## b-059

- **Tag:** `external_named`
- **Span:** `n.º 3 do artigo 169.º do Código de Procedimento`
- **Old status:** `external_named`
- **New status:** `external_named`
- **Old structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "169",
      "article_end": null,
      "number": "3",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "named:Código de Procedimento"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "169",
      "article_end": null,
      "number": "3",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "named:Código de Procedimento e de Processo Tributário"
}
```

- **Reason:** Official title is Código de Procedimento e de Processo Tributário (CPPT), not the truncated Código de Procedimento.

## b-063

- **Tag:** `code_by_name`
- **Span:** `Código do Procedimento Administrativo`
- **Old status:** `resolved`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **Reason:** Act-only name Código do Procedimento Administrativo: numbering_body null.

## b-068

- **Tag:** `ambiguous`
- **Span:** `número anterior`
- **Old status:** `ambiguous`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** Readable unsplit n.º in Código Civil art. 1715: n.º 1 then número anterior. Empty relative selectors kept.

## b-069

- **Tag:** `ambiguous`
- **Span:** `número anterior`
- **Old status:** `ambiguous`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** Readable unsplit n.º in Código Civil art. 1795. Empty relative selectors kept.

## b-071

- **Tag:** `ambiguous`
- **Span:** `número anterior`
- **Old status:** `ambiguous`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx",
  "relative": "previous_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** Readable unsplit n.º in Código Civil art. 2217. Empty relative selectors kept.

## b-083

- **Tag:** `repealing_clause`
- **Span:** `Código de Processo Penal`
- **Old status:** `historical`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "external:decreto-lei/16489/p"
}
```

- **Reason:** Repeal of the Código de Processo Penal approved by Decreto-Lei n.º 16489 (1929), not this 1987 code.

## b-084

- **Tag:** `reference_redirection`
- **Span:** `presente Código`
- **Old status:** `historical`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": "this_act",
  "selectors": [],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": "this_act",
  "selectors": [],
  "target_act": "this"
}
```

- **Reason:** presente Código names the act, not an article: numbering_body null; relative this_act kept.

## b-097

- **Tag:** `transitional_saving`
- **Span:** `n.º 2 do artigo 28.º`
- **Old status:** `historical`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx_3",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "28",
      "article_end": null,
      "number": "2",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx_3",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "28",
      "article_end": null,
      "number": "2",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** n.º 2 do artigo 28.º is the live regulation hook; the Portaria is what mantém-se em vigor.

## b-099

- **Tag:** `nested`
- **Span:** `alínea d) do n.º 3 do artigo 62.º`
- **Old status:** `missing`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": "anx_6",
  "relative": null,
  "selectors": [
    {
      "alinea": "d",
      "alinea_end": null,
      "article": "62",
      "article_end": null,
      "number": "3",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": "d",
      "alinea_end": null,
      "article": "62",
      "article_end": null,
      "number": "3",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "external:decreto-legislativo-regional/12/2005/A/a"
}
```

- **Reason:** São revogados … alínea d) do n.º 3 do artigo 62.º … do Decreto Legislativo Regional n.º 12/2005/A. historical (repeal verb); target is that DLR, not this act (original missing).

## b-110

- **Tag:** `ambiguous`
- **Span:** `artigos 37.º e 38.º`
- **Old status:** `ambiguous`
- **New status:** `not_ingested`
- **Old structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "37",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "38",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "37",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "38",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "external:lei-organica/2/2013/p"
}
```

- **Reason:** artigos 37.º e 38.º da Lei Orgânica n.º 2/2013, not ingested.

## b-129

- **Tag:** `code_by_name`
- **Span:** `Estatuto das Estradas da Rede Rodoviária Nacional`
- **Old status:** `resolved`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **Reason:** Act-only name Estatuto das Estradas da Rede Rodoviária Nacional: numbering_body null.

## b-132

- **Tag:** `internal_article`
- **Span:** `n.º 2 do artigo 2007.º`
- **Old status:** `missing`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "2007",
      "article_end": null,
      "number": "2",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "2007",
      "article_end": null,
      "number": "2",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "eli/dec-lei/47344/1966/p"
}
```

- **Reason:** n.º 2 do artigo 2007.º do Código Civil, in the corpus, not a missing CPC article.

## b-139

- **Tag:** `reference_redirection`
- **Span:** `n.º 5 do artigo 5.º`
- **Old status:** `historical`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "dec",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "5",
      "article_end": null,
      "number": "5",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "dec",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "5",
      "article_end": null,
      "number": "5",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** sem prejuízo do disposto no n.º 5 do artigo 5.º is the exception to the redirection, not a redirected reference.

## b-140

- **Tag:** `repealing_clause`
- **Span:** `Código de Processo Civil`
- **Old status:** `historical`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "external:decreto-lei/44129/p"
}
```

- **Reason:** Repeal of Decreto-Lei n.º 44 129 which approved the old Código de Processo Civil, not this 2013 code.

## b-141

- **Tag:** `approving_vs_annex`
- **Span:** `Artigo 7.º`
- **Old status:** `resolved`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "7",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "7",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "ambiguous"
}
```

- **Reason:** Quoted heading «Artigo 7.º» of Decreto-Lei n.º 42-A/2016 after passa a ter a seguinte redação. historical + ambiguous.

## b-145

- **Tag:** `repealing_clause`
- **Span:** `n.º 8 do artigo 53.º`
- **Old status:** `historical`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": "anx_3",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "53",
      "article_end": null,
      "number": "8",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "53",
      "article_end": null,
      "number": "8",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "named:Código do IRS"
}
```

- **Reason:** n.º 8 do artigo 53.º do Código do IRS in a repealing clause of OE 2025, not this budget law.

## b-147

- **Tag:** `code_by_name`
- **Span:** `Código dos Contratos Públicos`
- **Old status:** `resolved`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [],
  "target_act": "eli/dec-lei/18/2008/p"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "eli/dec-lei/18/2008/p"
}
```

- **Reason:** Act-only name Código dos Contratos Públicos: numbering_body null.

## b-151

- **Tag:** `reference_redirection`
- **Span:** `n.os 6 e 7 do artigo 3.º`
- **Old status:** `historical`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "3",
      "article_end": null,
      "number": "6",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "3",
      "article_end": null,
      "number": "7",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "3",
      "article_end": null,
      "number": "6",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "3",
      "article_end": null,
      "number": "7",
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** n.os 6 e 7 do artigo 3.º are the exception to the year-redirection (com exceção), not redirected references.

## b-159

- **Tag:** `lettered_article`
- **Span:** `artigos 19.º e 20.º-C`
- **Old status:** `missing`
- **New status:** `external_named`
- **Old structure:**

```json
{
  "numbering_body": "anx_9",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "19",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "20",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": "C"
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "19",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "20",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": "C"
    }
  ],
  "target_act": "named:RABEES"
}
```

- **Reason:** artigos 19.º e 20.º-C do RABEES, not OE 2025. named:RABEES / external_named.

## b-169

- **Tag:** `range_or_list`
- **Span:** `artigos 78.º, 79.º e 83.º`
- **Old status:** `resolved`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "78",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "79",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "83",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "78",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "79",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    },
    {
      "alinea": null,
      "alinea_end": null,
      "article": "83",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "eli/dec-lei/262/1986/p"
}
```

- **Reason:** artigos 78.º, 79.º e 83.º daquele diploma after Código das Sociedades Comerciais, not the Código do Trabalho.

## b-177

- **Tag:** `external_numbered`
- **Span:** `Lei n.º 35/2004, de 29 de Julho`
- **Old status:** `not_ingested`
- **New status:** `historical`
- **Old structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "external:lei/35/2004/p"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [],
  "target_act": "external:lei/35/2004/p"
}
```

- **Reason:** São revogados … Lei n.º 35/2004: repeal verb → historical, even though the numbered act is not ingested.

## b-182

- **Tag:** `approving_vs_annex`
- **Span:** `artigo 23.º`
- **Old status:** `resolved`
- **New status:** `eu`
- **Old structure:**

```json
{
  "numbering_body": "anx_4",
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "23",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": "23",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "eu:reg/2023/1113"
}
```

- **Reason:** artigo 23.º do Regulamento (UE) 2023/1113, not this law's anx_4 art. 23.

## b-198

- **Tag:** `ambiguous`
- **Span:** `número seguinte`
- **Old status:** `ambiguous`
- **New status:** `resolved`
- **Old structure:**

```json
{
  "numbering_body": "anx_5",
  "relative": "next_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": "anx_5",
  "relative": "next_number",
  "selectors": [
    {
      "alinea": null,
      "alinea_end": null,
      "article": null,
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **Reason:** Readable unsplit n.º in Constituição art. 290: n.º 1 número seguinte is n.º 2 in the same article text. Empty relative selectors kept.

## b-200

- **Tag:** `alinea`
- **Span:** `alínea b) do artigo 4.º`
- **Old status:** `resolved`
- **New status:** `not_ingested`
- **Old structure:**

```json
{
  "numbering_body": "anx",
  "relative": null,
  "selectors": [
    {
      "alinea": "b",
      "alinea_end": null,
      "article": "4",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "this"
}
```

- **New structure:**

```json
{
  "numbering_body": null,
  "relative": null,
  "selectors": [
    {
      "alinea": "b",
      "alinea_end": null,
      "article": "4",
      "article_end": null,
      "number": null,
      "number_end": null,
      "subalinea": null,
      "suffix": null
    }
  ],
  "target_act": "external:lei/8/75/p"
}
```

- **Reason:** alínea b) do artigo 4.º do diploma referido no número anterior = Lei n.º 8/75, not Constituição art. 4.
