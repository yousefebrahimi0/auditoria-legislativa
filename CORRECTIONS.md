# Corrections

This file logs every change to a published number or verdict. Each entry has a date, the old value, the new value and the reason.

No corrections have been logged. Phase 2 has not published findings.

Only findings with status `published` count toward headline numbers.

## Finding statuses

| Status | Meaning |
| --- | --- |
| candidate | Emitted by a detector. Never counted in headline numbers. |
| reviewed | Reviewed by the AI lawyer subagent with verbatim quotes from the authentic DR PDF. Verdict: confirmed, not an error, false positive, or already known. Tagged with a taxonomy class and where it sits. |
| re-checked | A blind second review (a sample, and every substantive finding) agrees. Disagreements go back to review. |
| proven in Lean | Where it applies, the structural claim is kernel-checked against the extracted model. |
| published | Passed review, and proof where it applies. Only these count toward headline numbers. |
| corrected | Later found wrong or reclassified. Recorded here with the date and the reason. |

## False-positive taxonomy

| Class | Meaning | Handling |
| --- | --- | --- |
| Enacted reference defect candidate | A citation whose target looks absent from the consolidated text. Not a confirmed defect. Renamed from `confirmed_enacted_defect` on 2026-12-17: that class was at 0.53 precision, so the old name overstated the evidence. Rows written before the rename used the old string and mean this class. | Candidate only |
| Consolidation slip | Error only in the DRE consolidated text. The enacted text, or a rectificação or republicação, is correct. | Reported separately |
| Rectified or republished | Apparent mismatch that a Declaração de Retificação or a republicação already resolves. | False positive |
| Repealed placeholder | The target exists as a revoked article (`Revogado`). The reference is stale in meaning but not dangling. | Separate class |
| Tagging / parser gap | The parser or the source markup missed structure (tables, annexes, subalíneas). | Tooling bug, not a legal defect |
| Editorial | Typo, spacing, or an old name with an obvious meaning. | Editorial list |
| Intent obvious | A renumbered target where the intended reference is clear. | Minor |
| Silent edit | A DRE consolidated text changed without a new amending or rectifying act. | First-class class; investigate before review |
| EU transposition gap | A Cellar NIM without a matching DR act, or the reverse. | Candidate list only (NIM data is thin) |

## False-positive taxonomy (v4)

| Class | Meaning | Handling |
| --- | --- | --- |
| Saving clause | A transitional or saving clause keeps the repealed target applicable to some cases. | Uncertain; not published as a defect |
| Reference redirected | A clause in the repealing act, or in a later act, says how references to the old provision are to be read. | False positive |
| Numbering body mix-up | The citation was resolved against the wrong article sequence of the same diploma (approving decree, annex, table). | Tooling bug, not a legal defect |
| Quoted amending text | The citation sits inside text quoted from another act. The citing act is not the speaker. | False positive |
| Spent provision | The citing provision did its work once, or was written for one period, so the stale citation has no present effect. | Reported separately |
| DRE state conflict | DRE's state field and its amendment note disagree about repeal, or DRE shows a repealed act with articles in force. | Consolidation slip or tooling issue; check the acts as published |
| Non-provision number | The number is not a provision (a registry entry, a road, an address, a journal issue). | False positive |
| Regional or series mismatch | The `/A`, `/M` or `/1` suffix was ignored or mixed up when matching the act. | Tooling bug, not a legal defect |
| Regional application | A regional act applies a national act and cites its articles without naming it. | False positive if the target resolves in the national act |
| Body starts later | A numbering body, partial annex or excerpt whose first article is not artigo 1.º. | Not a gap and not a finding |
| Normaliser body split | The missing number is stored in another numbering body of the same act. | Tooling, not a defect in that body |
| Omission marked in the text | The body text says the missing number was revoked, omitted or suppressed. | Not a gap |
| Unattached other act | The sentence names another act or code and the resolver does not attach it. | `ambiguous`; no finding against the citing act |
| Source repealed | The citing article or n.º is revoked. The target status stays `resolved` when the named number exists. `source_repealed` is true. | No finding from that citing unit |
| Roman subalínea | A line `i)`, `ii)`, `iii)` (and the rest of that roman series) is a subalínea of the current alínea. `i)` is the alínea only when the list has already reached `i`. | Not an alínea gap |
| Unused alínea letters | Portuguese lists skip `k`, `w` and `y`. `j)` followed by `l)` is a complete list. | Not an alínea gap |
| List restarts | A quoted `Artigo N.º`, a new `N -`, or a later list that starts again at `a)` is a new list. | Not an alínea gap |
| Ellipsis or glued letter | The previous alínea is only `[...]`, or the missing letter is already on that line after a semicolon (`fármacos;e)`). | Not an alínea gap |
| Multi-letter suffix | `138.º-AA`, `138.º-BE` and the same series are continued insertions, not a broken suffix. | Not a malformed suffix |
| Abbreviated statute | The words after the citation are an abbreviation (`EBF`, `LPCJP`, `CCP`, `ETAF`, `CIRS`, `CIRC`, `CIVA`, `CPA`, `CPTA`, `CPP`, `CPC`, `CC`, `CP`, `CT`, `CRP`, `LGT`, `RGIT`, and siglas taken from act titles). | Checked against that act when the corpus has exactly one match. Otherwise unverifiable: no finding against the citing act. `CRP` stays unresolved because the corpus also uses it for the Código do Registo Predial. |
| Other act named earlier | The articles are added to a decree named before the citation (`aditado ao Decreto n.º …`). | Checked against that act when it is in the corpus. Otherwise no finding against the citing act. |
| Other act after a list | A list of articles ends with `todos da Lei n.º …`, or the act is named after another citation in the same sentence. | Checked against that act when it is in the corpus. Otherwise no finding against the citing act. |
| Named regime or estatutos | `Lei do Orçamento do Estado`, `Lei Geral do Trabalho`, `Regime Geral …`, `regime jurídico …`, `dos Estatutos`, or `do Regulamento referido`. | Checked against one corpus title when the title is unique. A yearly budget law is not unique, so no finding. |
| Amending formula | `passa a ter a seguinte redação`, `é aditado`, `são revogados`, in the same sentence as the citation. | Separate class `amending_formula`, not an operative reference. |
| Glued n.º | A later n.º is printed in the previous n.º's text (`pretensão.2 - O interessado`). The frozen release did not split it. | The number is present. Not a missing-n.º finding. |
| EU treaty or foreign regulation | `TFUE`, `EMIR`, `REACH`, a `Convenção`, a `Diretiva`, `Regulamento (UE/CE)`. | Outside instrument. No finding against the citing act. |
| Inserted article heading | `Artigo N.º` at the start of text being inserted, or text after `com a seguinte redação` / `redacção seguinte`, or a republication annex. | Not checked against the citing act. |
| Sigla or code before the articles | `São aditados ao EBF os artigos …`, `É aditado ao Código …`, a code or regime named anywhere in the sentence. | Outside instrument. Checked only when the corpus has one act. |
| Anaphora to another act | `daquela lei`, `daquela lei orgânica`, `desse diploma`, `do mesmo decreto-lei`. | Not checked against the citing act. |
| Bare portaria | `da Portaria` with no `portaria n.º`. | Not checked against the citing act. A numbered portaria is still resolved. |
| Bare regulamento | `do regulamento` with no `presente` and no further name. | Not checked against the citing act. `do presente regulamento` stays a self-reference. |
| Civil Code numbers with the code unnamed | A citation whose article numbers span more than 200 and reach more than ten past the last stored article (`artigos 416.º a 418.º e 1410.º` in an act whose last article is 1113.º). | Not checked against the citing act. |
| Multi-letter suffix on the citation | The parser span stops at the first letter of `138.º-AA`. The detector reads the extra letters after the span. | Checked as `-AA`, not as `-A`. |
| Repealing clause with ainda | `São ainda revogados`. Up to three words may sit between `são` and `revogados`. | Class `amending_formula`, not an operative reference. |
| Renumbering formula | `passam a constituir` / `passa a constituir`. | Class `amending_formula`. |
| Suffix series that starts later | The first stored single-letter suffix is `C`, `E` or `F`. | Not a skip of `A` unless a neighbour stores `A` or `B`. A hole after that start (`C` then `E`) is still a skip. |
| Unused suffix letters | Suffixes skip `K`, `W` and `Y`, the same letters alíneas skip. | `J` then `L` is not a missing `K`. |
| Glued alínea mark | `b De decisões` (letter, space, capital) or a line that is only `)` while a list is in progress. | That letter is present. A cited `alínea i)` is not a missing letter when the line is the expected `i`. |
| Subalínea under a) | `a)` followed by `i)` as a subalínea, with no `b)` yet. | One false `alinea-skip:b` in the Phase 4a.2 numbering sample. |
| Two revoked endpoints | A body stores only two revoked articles far apart. The integers between them are not an internal gap of a live sequence. | Still emitted as `tagging_parser_gap`; false alarm in the precision sample |

## Phase 4b classes

These are candidates. They are not a lawyer's review. The as-of day for every temporal row is the corpus release date, 2026-12-17.

| Class | What it records |
| --- | --- |
| pending_repeal | A future repeal, caducidade or `vigora até` date, while the consolidation still shows the provision in force. The end day itself is still inside the period. |
| entry_into_force | Entry before publication, a vacatio that does not match the stated entry day, or an entry clause that cites an article this act does not store. Retroactive produção de efeitos is not a finding. |
| spent_transitional | A transitional period, including an EBF vigência of five years where the text states it, whose end is before the as-of day, while the article is still in the consolidation. It may still govern old cases. |
| consolidation_wording | A machine-checkable `passa a ter a seguinte redação` whose quoted sentence is not in the consolidated article, and no later amendment of that article is in the relations. |
| consolidation_added_absent | `é aditado o artigo` and the consolidated act does not store that article. |
| consolidation_repeal_present | `é revogado o artigo` and the article is still marked in force, without a `(Revogado.)` note. A repeal of a n.º or an alínea is not this class. |
| rectification_not_applied | `onde se lê` / `deve ler-se` and the old wording is still in the consolidation. No row on this release. |
| republication_newer | A republicação dated after the consolidation. The relations shard has no such verb, so no row. |
| extinct_body | A name taken from an extinction formula in this corpus, in an in-force article of another act. |
| obsolete_currency | A number of escudos or contos in an in-force article. |
| stale_reference | A citation of an act a relation repeals as a whole diploma, when that span is not already a broken reference. |

## Reference statuses (v4)

These are part of the data model. The parser stores a status on each extracted span. A target is reported `missing` only when the text leaves no other reading. Otherwise the status is `ambiguous`. `pending_repeal` is unused until a repeal or suspension in the relations has an effective date after the day the corpus was read.

| Status | Meaning | Becomes a candidate? |
| --- | --- | --- |
| resolved | The named provision exists and is in force. | No |
| missing | The target act is in the corpus and the named provision is not. | Yes |
| repealed | The target exists but is marked revoked or suspended. | Yes, as its own class, not as missing |
| pending_repeal | The target is in force, but a published repeal takes effect later. | Temporal candidate, with the effective date |
| ambiguous | The text allows more than one reading of the target. | No |
| historical | The citation refers to an earlier state: an amending or repealing clause, an approving decree, a transitional rule, or a republicação annex. | No |
| eu | The target is an EU act. | No; used by the transposition check |
| external_named | The target is named by a title that is not in the corpus. | No |
| not_ingested | The target is a numbered act that is not in the corpus. | No; counted in the coverage report |
| unverifiable_structure | The target article could not be split reliably, or it falls in a gap of DRE's data. | No; tagging / parser gap |

## Normaliser notes (not published findings)

These notes record parser fixes. They do not change a published number. No finding has been published.

- Repeated DRE timeline rows, including rows that differ only in `Epigrafe` or `ConsolidacaoFragmentoIndexOrdem`, are emitted once. The stored fields decide the identity.
- An empty division name uses one fallback for the stored label and the eId slug (`outro`), so the id is `…__outro_outro` and a repeat is `…__outro_outro__2`.
- Tags are stripped before HTML entities are unescaped, so table cells such as `&lt; 2 MW` and `NH3/NH4+` stay in the text.
- An in-force article with empty text and an epigraph of `(Revogado.)` (also `(Revogado)`, `Revogado.` and case or spacing variants) is stored as repealed, with a note that the status was inferred from the epigraph.
- Two diplomas that share an ELI keep the bare canonical id on the latest consolidation. The other is stored as `{base}~dr{DiplomaLegisId}` and listed in `<data-dir>/reports/canonical-collisions.json`. The contract check rejects a shared canonical id.
- Each DRE request has a wall-clock deadline and a capped retry. A hang is stored as a failed act.
