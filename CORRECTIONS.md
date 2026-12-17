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
| Confirmed enacted defect | Real defect in the authentic published DR text. | Publishable after review |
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
