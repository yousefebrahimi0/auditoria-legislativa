# Held-out citation cases

This is not the frozen benchmark. `benchmark/citations.jsonl` stays frozen. These seven cases were drawn from the corpus release `2026-12-17` and read against the act text before they were written down.

Seed: `auditoria-legislativa-phase3-heldout-v1`.

The draw keeps, inside each stratum, the lowest `sha256(seed + "\n" + act_id + "\n" + source_eid + "\n" + span)` values. The file records the cases that were then checked by hand. It is not a dump of parser output. A later edit has to say what was re-read.

`citations.jsonl` sha256: `66f2e7b1168bf9671cb0e64ac845a287f13b31a3fb3265735ba0766f8e1802ed`

## What was checked

| Id | Stratum | Reading |
| --- | --- | --- |
| h-001 | relative alínea | Artigo 131.º n.º 2 of the Código das Sociedades Comerciais cites alínea c) of the previous number. N.º 1 is in force. |
| h-002 | range | Artigos 2.º to 6.º of Decreto-Lei n.º 24/2022 are in the approving decree and are in force. |
| h-003 | presente diploma | The phrase names the citing act and no article. |
| h-004 | code by name | "Código da Estrada" is Lei n.º 72/2013. |
| h-005 | code by name | The consolidated title is "Código de Processo Civil". The citation writes "Código do Processo Civil". Both name Lei n.º 41/2013. |
| h-006 | range, repealed target | Artigos 43.º to 47.º of Lei n.º 67/98 are in the corpus and marked repealed. |
| h-007 | non-provision | "Diário da República" in the Código do Trabalho is the journal, not a provision. |

## Abbreviations

The frozen release does not use `DLR n.º`, `DRR n.º` or `DL n.º` as act citations. `DLR` occurs as the name DLRR, and `DRR` as the name DRRF. Those abbreviations are covered by unit tests on synthetic sentences, not by this file.

## Deferred

A bare code name is stored with the annex numbering body when the act has an annex. The benchmark notes say a citation that names only the act has a null numbering body. That difference is left as it was, because changing it was not required to read these cases.

Subalíneas are split only when they are roman numerals on their own lines under an alínea (`i)`, `ii)`). A broken letter sequence is not split.
