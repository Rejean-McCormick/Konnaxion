# EkoH and Smart Vote — Technical Specification

## 1. Ownership

```text
ethiKos / consultation owner   source participation facts
EkoH                           expertise / ethics / access context
Smart Vote                     lens + derived reading
```

These responsibilities remain separate even when their tables share a PostgreSQL search-path scope.

## 2. EkoH code

Primary packages:

```text
backend/konnaxion/ekoh/models/
backend/konnaxion/ekoh/services/
backend/konnaxion/ekoh/views/
```

Important services:

- `multidimensional_scoring.py` — domain score computation;
- `contextual_analysis.py` — non-authoritative analysis intake;
- `rating_access.py` — disclosure policy authority.

### 2.1 Canonical expertise taxonomy

EkoH uses **UNESCO ISCED-F 2013 / CITE-F 2013** as its external expertise-domain backbone. The complete standard contains 11 broad / 29 narrow / about 80 detailed fields; the default EkoH domain-bearing profile intentionally uses **10 broad (`01`–`10`) / 26 substantive narrow / 77 substantive detailed = 113 categories**.

`ExpertiseCategory` stores the official code/label hierarchy. ISCED-F identifiers classify domains; they do not themselves prove expertise or create Smart Vote influence. Konnaxion-specific finer-grained extensions must be explicitly separated from official ISCED-F codes.

See **`EkoH - Expertise Taxonomy (ISCED-F 2013).md`** for the canonical profile, exclusions, loader contract and versioning rule.

### 2.2 ESCO and Kristal EkoH extension

**Current implementation:** `backend/konnaxion/ekoh/catalog/esco_source.py` verifies pinned archive/ontology bytes, archive member and CRC, and ontology identity. It uses no Django/SQL and does not qualify RDF semantics. Run from `backend` with `python -m konnaxion.ekoh.catalog.esco_source --source-root <path>`; focused tests are in `tests/test_esco_source.py`.

**Lot 02 implementation (disposable PostgreSQL qualified after Fix01; Fix02 requalification pending):** a byte-pinned Turtle projection using RDFLib, a versioned `ekoh_catalog` storage app and explicit `public` SQL routing. `import_esco --source-root PATH --work-dir PATH --apply [--activate]` verifies original sources and a locally generated projection cache before writing, emits phase progress on stderr, serializes imports via a registry lock, compares provenance on replay and atomically activates only a requested version. GET `/api/v1/ekoh/catalogue/?q=...&locale=fr&version=1.2.1&limit=25&offset=0` exposes vocabulary only. Exact URI resolves historical/obsolete skills; lexical results are released skills, ordered preferred exact, alternative exact, prefix, then URI. Use the returned version on later pages. Language fallback for displayed preferred label is requested base language, English, then available source language; no invented translation. Unknown version 404, no active catalogue 503, invalid query 400. The World route reuses the same EkoH URLs only when the normal data plane is enabled; real World execution is not yet qualified. **Personal contract (not implemented):** The personal skill path must validate subject/issuer binding, catalogue version, authority and source revision, and enforce revocable sharing on discovery and direct profile reads. Scope, fields, counts, pagination and caches must not reveal hidden skills. Existing rating-access rules must not be reused as automatic skills permission. The PRF-24 candidate payload does not establish native Kristal admission. The v7 boundary and Worlds lock remain unchanged. No personal endpoint or migration is introduced here.

Follow the [implementation plan](EkoH%20-%20ESCO%20and%20Kristal%20EkoH%20-%20Implementation%20Plan.md) and [qualification ledger](../QUALIFICATION_STATUS.md). Smart Vote computation and CITE-F remain separate.

## 3. Smart Vote code

Primary packages:

```text
backend/konnaxion/smart_vote/models/
backend/konnaxion/smart_vote/services/
backend/konnaxion/smart_vote/views/
backend/konnaxion/smart_vote/tasks/
```

Important reading path:

- `SourceConsultationBinding` explicitly binds a source object to a Smart Vote consultation;
- `ConsultationRelevance` defines relevant EkoH domains;
- `reading_service.py` reads ethiKos stances and EkoH context;
- `EthikosTopicReadingView` exposes the derived reading.

## 4. Current strong alignment

The following existing behaviors should remain:

- ethiKos stances are read-only inputs to the reading service;
- a source binding is explicit rather than guessed by title;
- lens identity is content-hashed;
- EkoH input identity is hashed into `snapshot_ref`;
- baseline and advisory result are separate;
- advisory exclusions do not delete source stances;
- participant details are filtered by server-side rating access;
- contextual AI analysis does not silently mutate expertise scores.

## 5. Remaining implementation alignment

The older Smart Vote ballot/aggregation path still stores `weighted_value` directly on `Vote` and aggregates it into `VoteResult`. That path must be reconciled with the reading architecture so that a source ballot and a derived reading are not the same stored object.

The UI must not present a global `Smart Vote Weight`. Smart Vote influence is contextual to an explicit consultation/lens; implementation exceptions are listed in `../CODE_ALIGNMENT_NOTES.md`.

See `../CODE_ALIGNMENT_NOTES.md` for exact paths.
