# Data sources and provenance

Current consolidated texts come from the Diário da República Eletrónico. Raw responses stay in local storage (or Cloudflare R2 when credentials exist). The repository keeps the normalised JSON, relations and manifests.

The owner confirmed with INCM, verbally on 16 December 2026, that a bulk download of the consolidated acts and reuse of the normalised dataset are permitted. Collection stays polite: at most one request per second per host, the identifying User-Agent, and retries with backoff on HTTP 429 and 5xx.

Official legislative texts are not copyrighted in Portugal (Código do Direito de Autor e dos Direitos Conexos, art. 8.º). This project's dataset, annotations and findings are CC BY 4.0. Attribute the source as "Diário da República Eletrónico, INCM".

PGD Lisboa and the Tribunal Constitucional website are compare-only. Their text is not stored. Rate limits and the compare-only flag are in `config/sources.yml`.

## Normaliser

Relation rows are deduplicated on the fields that are stored. Repeated `ModificacoesList` rows, and rows that differ only in `Epigrafe` or `ConsolidacaoFragmentoIndexOrdem`, produce one relation. The first copy is kept and the list is sorted.

An empty division name is stored as its kind (`outro` when the fragment is not a known division). The eId slug is computed from that stored label, so an unnamed fragment is `dec__outro_outro` (and `dec__outro_outro__2` for the next one), matching the contract.

HTML is cleaned by stripping tags and then unescaping entities. Doing it the other way turned `&lt; 2 MW</td>` into a tag and dropped the cell.

An in-force article (`VersaoEstadoId` 6) with empty text and an epigraph of `(Revogado.)`, `(Revogado)`, `Revogado.` or the same words with different case or spacing is stored as repealed. A note says the status was inferred from the epigraph. The raw `VersaoEstadoId` is kept.

Two diplomas can share an ELI path. The bare canonical id stays with the primary/latest consolidation: the greatest `DataUltimaConsolidada`, then the greatest publication date, then the greatest `DiplomaLegis` id. The others are stored as `{base}~dr{DiplomaLegisId}` (for example `eli/decregul/31/1983/p~dr312835`), or `{base}~frag{frag_id}` when the diploma id is missing. A different source URL never overwrites a file. Each collision is listed in `<data-dir>/reports/canonical-collisions.json`. The contract check rejects two stored acts with the same canonical id.

Each DRE request has connect, read, write and pool timeouts plus a 120 second wall-clock deadline. A request that never completes fails the attempt. Retries are capped at four with exponential backoff. The crawl records that failure and continues.

Rebuild normalised JSON from the stored responses, without contacting DRE, then re-check it:

```bash
uv run legiaudit renormalize --data-dir /workspace/auditoria-data
uv run legiaudit check-contracts --data-dir /workspace/auditoria-data
```
