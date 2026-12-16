# Data sources and provenance

Current consolidated texts come from the Diário da República Eletrónico. Raw responses stay in local storage (or Cloudflare R2 when credentials exist). The repository keeps the normalised JSON, relations and manifests.

The owner confirmed with INCM, verbally on 16 December 2026, that a bulk download of the consolidated acts and reuse of the normalised dataset are permitted. Collection stays polite: at most one request per second per host, the identifying User-Agent, and retries with backoff on HTTP 429 and 5xx.

Official legislative texts are not copyrighted in Portugal (Código do Direito de Autor e dos Direitos Conexos, art. 8.º). This project's dataset, annotations and findings are CC BY 4.0. Attribute the source as "Diário da República Eletrónico, INCM".

PGD Lisboa and the Tribunal Constitucional website are compare-only. Their text is not stored. Rate limits and the compare-only flag are in `config/sources.yml`.
