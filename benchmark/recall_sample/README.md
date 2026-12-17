# Recall sample

160 articles from release `2026-12-17`. The draw is the lowest `sha256` of

`auditoria-legislativa-phase4a-recall-v1`, a newline, the canonical id, a newline, and the article eId.

`citations.jsonl` is every citation in those articles. The `reading` quotes the Portuguese window. Spans the parser returns were checked to be that slice of the unit text. Two of them name a code the parser cut off (`Código Civil`, `Código Penal`); the gold span includes the code. `Código IGF` and `Código STCW` are external names the parser did not mark. A cue for `código de actividade` or `código da certidão permanente` is not a citation.

These labels are AI-generated and not lawyer-reviewed. The draw stops at 160 articles. A sample of 300 to 400 was not finished.

`reports/phase4a/recall-baseline.json` is the score. The Phase 4a CI job fails if a later score is lower.
