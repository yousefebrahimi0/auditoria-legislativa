# Phase 3 summary

These files are the committed record of the parse of corpus release `2026-12-17`. The article trees and the citation list stay outside git (`.local/phase3/` after a local run).

| File | What it is |
| --- | --- |
| `summary.json.xz` | Counts from `legiaudit parse-corpus` on all 6,099 acts. xz of compact JSON. |
| `benchmark-baseline.json` | Precision, recall, structure and status before the Phase 3 parser changes. The regression gate fails below these numbers. |
| `benchmark-after.json` | The same scores after those changes, including the per-stratum `by_tag` table. |
| `blind-baseline.json` | Precision, recall, structure and status of the current parser on `benchmark/heldout/blind.jsonl`. The Phase 3 job fails if a later score is lower. |

The sha256 values inside `summary.json.xz` match `.local/phase3/MANIFEST.json` for the run that produced this file. Re-running the command rewrites the summary. Do not edit the numbers by hand.
