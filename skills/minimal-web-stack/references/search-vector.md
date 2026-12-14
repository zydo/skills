# Search and vectors: Postgres FTS + pgvector

Home doc for layers **§9.11, §9.12** (no numbered rule owns search or
vectors; the choices live in §2 and §6). Load this doc when adding search —
especially non-English search — or embeddings/similarity features.

## Decision

Full-text search = Postgres `tsvector` + GIN indexes, plus `pg_trgm` for fuzzy
matching. Vectors = `pgvector` with HNSW, `halfvec` storage, and
`hnsw.iterative_scan` (pgvector 0.8+) when filtering. Both live in the same
Postgres as everything else; no Elasticsearch/OpenSearch, no standalone vector
database.

## Rules

No numbered rule covers search or vectors. The binding statements are:

- §2: the database enables `pgvector` and `pg_trgm`.
- §6: Elasticsearch/Algolia → `tsvector` + GIN + `pg_trgm`; vector databases →
  `pgvector` + HNSW; MongoDB → `jsonb` + GIN.
- §9.11/§9.12 evolution keeps Postgres as the source of truth; external
  stores are synced by jobs.

## Templates

No template ships for search or vectors; add tables and indexes to the owning
module's `schema.ts`. Remember: `CREATE INDEX CONCURRENTLY` for HNSW/GIN
indexes on large tables runs as a separate one-off task (R2, postgres.md).

## Known traps

- Postgres built-in full-text search does no Chinese segmentation, and
  segmentation extensions are usually unavailable on managed Postgres — use
  `pg_trgm` as the interim; check Render's official extension list (§9.11).
- With filters, HNSW by default scans the index once and then filters, so
  recall drops — enable iterative scan from pgvector 0.8 (§9.12).

## Limits and scale path

### §9.11 Full-text search: Postgres FTS

- **Limits**: built-in full-text search does no Chinese segmentation;
  segmentation extensions are generally unavailable on managed Postgres — the
  available set is whatever Render's official list says. Relevance tuning,
  spelling correction, facets and synonyms are limited.
- **Bottleneck signals**: users explicitly complaining about search quality.
  The product needs Chinese or Japanese search. Document counts reaching tens
  of millions with complex ranking requirements.
- **Do this first**: fuzzy matching via `pg_trgm`. Weight the `tsvector` per
  field. Log zero-result search queries and improve against them.
- **Evolution candidates**: Meilisearch or Typesense — Postgres stays the
  source of truth, with a job syncing the index. At larger scale, consider
  OpenSearch.

### §9.12 Vector search: pgvector

- **Limits**: the HNSW graph must stay resident in memory for low latency.
  With filters, the default single index scan before filtering lowers recall;
  from 0.8, iterative scanning can be enabled. Vector indexes have no built-in
  sharding. Vectors share database resources with business data; index builds
  are memory- and IO-heavy.
- **Bottleneck signals**: p95/p99 latency rising while CPU is idle — the index
  no longer fits in memory. Filtered queries returning fewer rows than LIMIT.
  Vector counts in the millions — rule of thumb: 16 GB of memory holds about
  2–3M halfvec vectors at 1536 dimensions.
- **Do this first**: store as `halfvec`. Enable `hnsw.iterative_scan`. Binary
  quantization with re-ranking. Send vector queries to a read replica.
- **Evolution candidates**: a dedicated vector store (Qdrant, Turbopuffer,
  …) — Postgres stays the source of truth, synced by a job.

## Not added here

Elasticsearch/OpenSearch, standalone vector databases, graph databases — see
not-adding.md for reasons and reconsider triggers.

## Sources

- Scaling vector search in Postgres: https://clickhouse.com/resources/engineering/scale-vector-search-postgres
- pgvector iterative scan: https://www.crunchydata.com/blog/hybrid-vector-search
