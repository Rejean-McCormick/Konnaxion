# EkoH and Smart Vote — Data Model

<!-- ekoh-local-20261210:begin -->
**Complément de stockage local (10 décembre 2026).** Les tables historiques du catalogue PostgreSQL restent décrites ci-dessous ; le lecteur opt-in SQLite sert une projection publique hors World, sans migrer les dossiers et consentements. [Architecture, identité et limites](EkoH%20-%20Local%20Catalogue%20and%20FakePlant%20-%202026-12-10.md).
<!-- ekoh-local-20261210:end -->

## Canonical EkoH models

```text
ExpertiseCategory
UserExpertiseScore
UserEthicsScore
ScoreConfiguration
ScoreHistory
ConfidentialitySetting
RatingVisibilitySetting
RatingAccessScope
RatingScopeSubject
RatingAccessGrant
ContextAnalysisLog
ExperienceRevision
CompetenceRevision
ExperienceConsent
```

## ExpertiseCategory taxonomy contract

`ExpertiseCategory` is the hierarchical **ISCED-F 2013 / CITE-F 2013** domain catalogue used by EkoH. The active profile contains **113 categories: 10 broad (`01`–`10`), 26 substantive narrow and 77 substantive detailed fields**.

Key taxonomy fields are:

```text
code    official ISCED-F code
name    official label
parent  parent category
depth   0 / 1 / 2
path    ltree hierarchy path
```

The full ISCED-F classification is broader (11 / 29 / about 80). EkoH intentionally excludes generic and special catch-all coding categories from default expertise scoring. See `EkoH - Expertise Taxonomy (ISCED-F 2013).md`.

## ESCO reference catalogue and private dossier — implemented through GC3c

`ekoh_catalog` is a separate Django app with migration `0001_initial`. Six reference-only tables in explicit PostgreSQL `public`: `ekoh_catalog_release`, `ekoh_catalog_concept`, `ekoh_catalog_term`, `ekoh_catalog_edge`, `ekoh_catalog_description`, `ekoh_catalog_association`. Concept identity is `(release, URI)`; terms and source relationships belong to that release. The release registry retains source/projection provenance; at most one version active. No person data in this catalogue. Shared reference storage is not shared personal access.

| Model / migration | Physical table | Stored fields / scope |
|---|---|---|
| `ExperienceRevision` / `0004_experience_revision` | `ekoh_experience_revision` | owner FK, world_id, release_id, experience_id UUID, revision, withdrawn, payload JSON, payload_sha256, created_at |
| `CompetenceRevision` / `0005_competence_revision` | `ekoh_competence_revision` | same structure with competence_id UUID; payload contains typed ESCO URI, optional exact experience link, citations and valuations |
| `ExperienceConsent` / `0006_experience_consent` | `ekoh_experience_consent` | owner and recipient FKs, world_id, release_id, grant_id UUID, resource_type/id/revision, purpose, fields JSON, optional organization_scope_id, starts_at, expires_at, revoked_at, created_at |

All three are provisioned in the WorldRelease auxiliary schema; real global human identity is referenced, not recreated. `personal_scope` checks the authenticated human and exact authorized runtime/schema; there is no fallback to public or legacy private tables. The two declaration models have a unique owner/world/release/UUID/revision key and positive revision; service writes are append-only with replay/conflict checks and terminal withdrawal tombstones. Consent is unique by world/release/grant UUID, references an exact resource revision, has purpose/type/validity checks and audience/owner indexes. Revocation is terminal; stale linked experience or resource revision invalidates the active projection. No deletion of history by ordinary withdrawal or revoke.

All three models declare `worlds_clone_rows = False`: Worlds provisions empty target tables, excludes rows on fork/snapshot/restore/rollback and refuses incompatible clone dependencies. The original release retains rows; promotion of an existing release does not delete them. No automatic portability or archive/backup sanitization.

Valuations are structured data inside competence payloads, not canonical verified assertion rows. There is no new evidence-byte store, native assertion registry, persistent Expertise Lens, private derived-profile table or discovery index. Personal Lens and discovery are on-demand authorized projections; no writes to legacy `UserExpertiseScore`, no new Smart Vote processing. Legacy rating access models remain separate. See the [technical specification](EkoH%20and%20Smart%20Vote%20-%20Technical%20Specification.md) for exact wire fields and [qualification](../QUALIFICATION_STATUS.md).

## Canonical Smart Vote context models

```text
Consultation
ConsultationRelevance
SourceConsultationBinding
```

## Current Smart Vote ballot/aggregate models

```text
VoteModality
Vote
VoteResult
VoteLedger
```

These physical models exist in the current code. Their use must obey the architecture rule that source participation and derived weighting are distinct. `weighted_value` and weighted aggregate state are not a substitute for a versioned reading contract.

## Binding

`SourceConsultationBinding` uses:

```text
source_type
source_id
source_key
consultation
metadata_json
```

For ethiKos:

```text
source_type = "ethikos_topic"
source_id   = string form of EthikosTopic primary key
```

This preserves source ownership and avoids title-based matching.

## Relevance

`ConsultationRelevance` binds a Smart Vote consultation to an EkoH `ExpertiseCategory` with a weight and optional criteria metadata.

Input validation should ensure the relevance vector is non-negative and normalized according to the declared lens policy.

## Reading

A reading is not currently represented by a dedicated persisted model in the inspected code; the ethiKos reading endpoint computes it on demand. Durable publication/replay requires persistent or recoverable inputs/reading artifacts.
