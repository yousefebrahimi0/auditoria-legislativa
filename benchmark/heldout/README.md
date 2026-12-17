# Held-out citation cases

This directory is not the frozen benchmark. `benchmark/citations.jsonl` stays frozen.

## Targeted

`targeted.jsonl` has seven cases (sha256 `66f2e7b1168bf9671cb0e64ac845a287f13b31a3fb3265735ba0766f8e1802ed`). They were read while the Phase 3 parser changes were checked: a relative alínea, an in-force range, `presente diploma`, Código da Estrada, Código do Processo Civil (`do` against the consolidated `de`), a repealed range in Lei n.º 67/98, and `Diário da República` as a non-provision.

Seed: `auditoria-legislativa-phase3-heldout-v1`.

The frozen release does not use `DLR n.º`, `DRR n.º` or `DL n.º` as act citations. Those abbreviations are covered by unit tests.

## Blind

`blind.jsonl` has 96 cases: 80 citations and 16 non-citations. sha256 `2e221597171da5e46c3b6be79261f5866693687bc41eee86d219cf05990b4956`. Seed: `auditoria-legislativa-phase3-blind-v1`.

The draw does not look at which parser rules changed. From the full-corpus parse of release `2026-12-17`, each parser `kind` keeps the five citations with the lowest `sha256(seed + newline + act id + newline + source eid + newline + span start)`. One non-citation window is then taken from the unit of the lowest citation in that kind: the unmasked run of at least 40 characters with the lowest hash, cut to at most 90 characters on a space.

Each span was read against the act text. The expected status uses the ten data-model statuses. A bare article number that exists in two numbering bodies is `ambiguous`. Text inside «…», and a unit that is a repeal list, is `historical`. The parser was not edited to match this file.

`reports/phase3/blind-baseline.json` is the score of the current parser. The Phase 3 CI job fails if a later score is lower. The misses are listed in [docs/phase3.md](../../docs/phase3.md).

## Phase 4a

`phase4a.jsonl` has 96 citations. Ninety are the lowest `sha256(auditoria-legislativa-phase4a-heldout-v1 + newline + canonical id + newline + source eId + newline + span start)` in each of the five ambiguous causes from the Phase 3 parse (18 each). Six more are the blind-set misses named in `docs/phase3.md`: the cut-off decree after `e seguintes`, two titles cut at a short prefix, the alínea list `a) a d), h) e i)`, the range ending `33.º-A`, and `número anterior` inside a repealed artigo. Each `reading` is the European Portuguese sentence, not a dump of the parser. `reports/phase4a/heldout-baseline.json` is the score after those rules. The Phase 4a CI job fails if a later score is lower.
