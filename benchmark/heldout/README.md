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

## Phase 4a development set

`dev.jsonl` has 96 citations. It was read while the numbering-body rules were written, so it is not held-out. Ninety rows are the lowest hash in each of the five Phase 3 ambiguous causes (18 each), seed `auditoria-legislativa-phase4a-heldout-v1`. Six more are the misses named in `docs/phase3.md`.

## Negative self-reference set

`negative-selfref.jsonl` is a short development set, not a score gate. Each sentence is a false alarm from the Phase 4a or Phase 4a.2 review: the article number was checked against the citing act even though the sentence names another instrument, or the words are inserted text. The unit test asserts that none of them emits a broken-reference finding. It is not held-out and it does not move the frozen floors.

## Phase 4a blind set

`phase4a-blind.jsonl` was drawn after the parser and detectors stopped changing. Seed `auditoria-legislativa-phase4a-blind-v2`. Fourteen citations from each of act-collision, multi-body, range and unsplit-número, and all five remaining relative-cross citations. The draw is the lowest `sha256(seed + newline + canonical id + newline + source eId + newline + span start)`. The expected status was read from the article text. `reports/phase4a/blind-baseline.json` is that score. The Phase 4a CI job fails if a later score is lower. The parser was not changed after this score.
