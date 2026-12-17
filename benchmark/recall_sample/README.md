# Recall sample

300 articles from release `2026-12-17`. The draw is the lowest `sha256` of

`auditoria-legislativa-phase4a-recall-v2`, a newline, the canonical id, a newline, and the article eId.

147 of those articles contain a citation marked by the reader below. `citations.jsonl` has 327 citations. `articles.jsonl` lists all 300.

## How the labels were made

The labels were not copied from the citation parser. The parser was not called while they were written.

A separate reader pattern marked spans in the article text, and in each split n.º when the article is split. The pattern looks for an artigo, a n.º, an alínea attached to an artigo, a relative phrase (`número anterior`, `artigo anterior`, `presente artigo`), a code or statute title, an act number, and a European directive or regulation. A bare `alínea c)` with no artigo is not a citation. `Artigo matricial`, `Diário da República`, `código de actividade` and `código da certidão permanente` are not citations.

Status and target were then read from the words in the span and from the release:

- A relative phrase is labelled from the phrase. `Presente artigo` is this article. `Número anterior` is resolved when that article's split n.ºs have a previous row, and missing when the citing n.º is the first. Unsplit text stays ambiguous. The citing unit being repealed does not change that status.
- A code or statute is matched to `designacao`, `approved_title` and `title`. One hit is that act. Several hits stay ambiguous. No hit is `external_named`.
- An act number is matched to type, number and region. One hit is that act. None is `not_ingested`.
- An internal article is resolved when that number and suffix exist in one body, or in the citing body when several bodies have it. A repealed or suspended target is `repealed`. A number with no stored article is `missing`.
- A span inside `«...»`, or after `passam a ter a seguinte redação`, is `historical`.

The score was computed once after that and was not used to edit the labels, the parser or the detectors.

An earlier 160-article sample (seed `auditoria-legislativa-phase4a-recall-v1`) was withdrawn. Its labels were copied from parser output, which is why structure and status were both 1.

These labels are AI-generated and not lawyer-reviewed.

`reports/phase4a/recall-baseline.json` is the score. The Phase 4a CI job fails if a later score is lower.
