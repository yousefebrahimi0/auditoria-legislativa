# Contract failures analysis

Generated 17 Dec 2026 (WET). Investigation only; the repo and the stored data were not modified.

## Verification

I re-ran `check_payload` from `src/legiaudit/contracts/check.py` on all 6,098 stored normalised acts and their relations files. Result: **136 acts fail**, and they are exactly the 136 acts whose progress record has `contract_passed: false`.

| Class | Acts | Failure messages |
| --- | --- | --- |
| Repeated relation id (`relation_target`) | 115 | 370 |
| Division eId not in stable form (`unstable_eid`) | 14 | 16 |
| Table cell text missing from normalised text (`dropped_annex_or_table`) | 5 | 5 |
| In-force article with no text and no note (`empty_article_text`) | 2 | 44 |

These match the watch-run counts (115 / 14 / 5 / 2). Each failing act fails in only one class. One correction to the watch summary: of the 14 division-eId acts, 9 are `dec__outro_node` (the approving act or despacho body), and only 5 are annex bodies (`anx…`). The offending eIds end in `_node`, not `_outro`.

## 1. Repeated relation id: 115 acts

**Cause: a genuine DRE data quirk, which the normaliser passes through.** `relations_from_timeline` in `src/legiaudit/relations/timeline.py` builds the relation id as a hash of target, source, type, DRE note, affected label, path, effective date and target fragment version. It emits one row per timeline modification and does not deduplicate.

I recomputed the ids from the stored raw timelines. There are 323 repeated ids across the 115 acts, and every repeated row is byte-identical in the normalised output:

- 289 ids: DRE lists the same modification twice or more inside one modifying-act entry, with identical raw rows.
- 32 ids: the raw rows differ only in `Epigrafe`, which is not part of the id and is not stored in the relation.
- 2 ids: the raw rows differ only in `ConsolidacaoFragmentoIndexOrdem` ("0.0" vs "0.00"), which is also not stored.

Multiplicity: 287 ids appear twice, 28 three times, 6 four times, and 1 each five and six times. By type: amends 247, amendment_note 39, repeals 19, rectifies 17, entry_into_force 1.

Examples:
- `eli/dec-lei/110-a/1981/p`: id `8e2d4b5f2c8628ca`, amendment_note from Portaria n.º 88/2002 on "Artigo 6.º" (Capítulo I > Secção II). The raw timeline repeats the identical row.
- `eli/dec-lei/116-a/2006/p`: id `e1f186936aab7df1`, amends from Decreto-Lei n.º 88/2009 on "Artigo 7.º" (Capítulo IV). Identical raw rows.
- `eli/dec-lei/220/2008/p`: id `235642f7095d02d6`, amends from Decreto-Lei n.º 224/2015 on Artigo 16.º. The two raw rows differ only in Epigrafe: "Projectos e planos de SCIE" vs "Projetos de SCIE e medidas de autoproteção".
- `eli/dec-lei/139/2012/p`: id `9eddd1a4a808b7cd`, Nota on "Diploma" from DL 55/2018. The rows differ only in index order "0.0" vs "0.00".

The contract is right to require unique ids. The fix belongs in the normaliser: drop exact duplicate relation rows, keeping the first, and record how many were dropped in a note. No information is lost, because the differing fields are not stored.

## 2. Division eId not in stable form: 14 acts

**Cause: a normaliser bug, a mismatch between the eId fallback and the stored label.** In `dre_tree.py`, a division gets `slug = _slug(label) or "node"`, but it is stored with `label = label or kind`. When the DRE fragment has an empty `Name`, the eId uses `node` while the stored label becomes `outro`. The contract recomputes the base from the stored label and expects `…__outro_outro`. The raw trees confirm `Name: ""` for these fragments, for example fragment 75729283 in `eli/desp/10956/2014/p` (FullName "Ato > ") and 75678482 in `eli/dec-lei/119/1983/p`.

The 14 acts, with the offending eIds:
- `dec__outro_node`: eli/declegreg/4/2000/m, eli/desp/10956/2014/p, eli/desp/11310/2019/p, eli/desp/1739/2020/p, eli/desp/4837/2026/p, eli/port/159/2002/p, eli/port/310/1995/p, eli/port/550-e/2004/p, eli/regul/1403/2024/p (9 acts)
- `anx__outro_node`: eli/dec-lei/119/1983/p
- `anx__outro_node` and `anx__outro_node__2`: eli/port/110/2011/p
- `anx_2__outro_node` and `anx_3__outro_node`: eli/port/249/2022/p
- `anx_5__outro_node`: eli/dec-lei/297/1999/p
- `anx_8__outro_node` and `anx_9__outro_node`: eli/dec-lei/387-c/1987/p

Examples of content: in eli/desp/10956/2014/p the node holds the "Sinopse curricular". In eli/port/110/2011/p the nodes hold "(ver documento original)", with epígrafes MAPA I and MAPA II.

Fix: use one fallback in both places. For example, compute the slug from the stored label (`label or kind`), which gives `outro_outro`. Changing eIds changes hashes, so this needs a re-normalisation from the stored raw data and new manifests.

## 3. Table cell text missing from normalised text: 5 acts

**Cause: a normaliser bug.** `_clean_text` calls `unescape()` before `TAG_RE.sub()`. An escaped `&lt;` in a cell becomes a literal `<`, and then `<[^>]+>` matches from that `<` to the next `>`, which is the closing `</td>`. The cell text is deleted from the normalised text. The cell list keeps it, because inside one cell there is no following `>`. The same happens with `&lt;` followed later by `>`.

- `eli/port/410/2019/p`, Artigo 2.º (`dec__art_2`): cells `< 2 MW` and `≥ 2 MW e < 5 MW` are missing. The raw cell is `&lt; 2 MW</td>`.
- `eli/dec-lei/89/2008/p`, Anexo V: cell `< 65` is missing.
- `eli/dec-lei/113/2013/p`, Anexo V: cell `NH3/NH4+< 0,1 (*) mg/L, NO2-< 0,3 mg/L,NO3-< 25 mg/L` is missing. The kept text shows only "NH3/NH4+" before the next cell.
- `eli/dec-lei/96/2026/p`, Anexo II: the same NH3/NH4+ cell is missing.
- `eli/desp/12678/2023/p`, Parte Tabela I: 5 cells are missing, for example `RC < 50 % do IAS` and `50 % < RC a ≤ 75 % do IAS`. The kept text reads "…ao RCRC 10 %50 % 15 %…".

This is real text loss, not a contract that is too strict. Fix: strip tags first and unescape afterwards, or escape literal `<`/`>` correctly. Then re-normalise and add regression tests built from these fragments.

## 4. In-force article with no text and no note: 2 acts, 44 articles

**Cause: a normaliser bug in state assignment, with a DRE quirk behind it.** DRE marks these articles with the epígrafe "(Revogado.)" but leaves `VersaoEstadoId` = 6, which the normaliser maps to `in_force`. The text is empty and there is no DRE note.

- `eli/dec-lei/111-b/2017/p` (Código dos Contratos Públicos): 36 articles, for example `anx_15__art_6`, `anx_15__art_30`, `anx_15__art_219` to `anx_15__art_236`.
- `eli/dec-lei/231/2007/p`: 8 articles, `anx__art_84`, `anx__art_85`, `anx__art_87` to `anx__art_92`.

Across the corpus, all 44 articles whose epígrafe is "(Revogado.)" are `in_force` with empty text, and they are exactly these 44. Separately, 814 in-force articles have text starting with "Revogado", which the contract accepts because they have text. Fix: treat an epígrafe of "(Revogado.)" (and possibly text that is only "Revogado.") as `repealed`, or record it as a DRE note. The classification should be reviewed before it feeds the temporal checks.

## 5. 6,098 normalised acts vs 6,099 done

**Cause: a canonical_id collision.** Two sitemap URLs both normalise to `eli/decregul/31/1983/p`:
- `https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar/1983-202345754`, collected at 23:24:52 UTC (23:24 WET)
- `https://diariodarepublica.pt/dr/legislacao-consolidada/decreto-regulamentar/1983-202402835`, collected at 23:24:55 UTC (23:24 WET)

Both progress records are `done` with `contract_passed: true`, and the manifest lists both. The second write overwrote the first. The stored file and `intermediate/eli_decregul_31_1983_p.json` belong to 1983-202402835. The texts differ:
- The lost version (202345754) has DiplomaLegis id 312835 and 57 fragments. It has Artigo 12.º as its own fragment and no Anexo I–V.
- The kept version (202402835) has DiplomaLegis id 297783 and 69 fragments. The Artigo 12.º text sits inside the Capítulo IV division. It adds Anexo I (código deontológico), the Anexo II-1..5, III-1..5 and IV placeholders "(ver documento original)", and Anexo V.
- Artigo 30.º differs: the lost version has an extra n.º 4.
- Both have the same amendment timeline (Lei n.º 14/2015, Decreto-Lei n.º 229/2006).

The raw responses of the lost version are still stored locally and are not referenced by any normalised file. Open decision: keep one version, or keep both under distinct ids. The collector should detect collisions instead of silently overwriting.

## Recommended code fix (for a cloud agent, with tests)

1. Deduplicate identical relation rows in `relations_from_timeline` and count the drops. Expected result: 115 acts pass.
2. Make the empty-label division slug consistent with the stored label. Expected result: 14 acts pass.
3. Strip HTML tags before unescaping entities in `_clean_text`. Expected result: 5 acts pass and the lost cell text returns.
4. Map epígrafe "(Revogado.)" to `repealed`, or record it as a note. Expected result: 2 acts pass.
5. Detect two URLs that map to one canonical_id, and report or keep both instead of overwriting.
6. Also fix the request hang and timeout seen overnight.

Each fix needs unit tests built from the examples above, held-out from the frozen benchmark. Re-normalise from stored raw data, without re-crawling, and re-run the contract check. Expected result: 0 contract failures, and 6,099 distinct outputs or an explicit collision record.
