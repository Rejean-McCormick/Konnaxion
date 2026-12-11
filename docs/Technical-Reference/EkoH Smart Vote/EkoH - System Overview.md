# EkoH — System Overview

<!-- ekoh-local-20261210:begin -->
**Stockage et usage actualisés (10 décembre 2026).** EkoH peut consommer le catalogue public ESCO compact en SQLite, indépendant des dossiers privés du WorldRelease, et chercher des savoir-faire dans le scénario FakePlant. Voir [état et frontières](EkoH%20-%20Local%20Catalogue%20and%20FakePlant%20-%202026-12-10.md). Les invariants de scores, provenance, contextualisation et consentement restent inchangés.
<!-- ekoh-local-20261210:end -->

## Purpose

EkoH is Konnaxion's contextual expertise, ethics/reliability and rating-access domain.

It answers questions such as:

- what expertise domains are demonstrated by a participant;
- what evidence/rules produced a score;
- what rating detail a viewer is allowed to see;
- what contextual snapshot may be used by a declared Smart Vote reading.

EkoH does **not** decide civic outcomes and does not own source ballots or ethiKos stances.

## Canonical backend

```text
backend/konnaxion/ekoh/
```

Canonical model families:

- expertise taxonomy;
- per-user/domain expertise score;
- ethics/reliability context;
- score configuration/history;
- confidentiality;
- rating visibility/access scopes/grants;
- contextual analysis log.

## Expertise taxonomy

The canonical EkoH domain hierarchy is version-pinned to **UNESCO ISCED-F 2013 / CITE-F 2013**. EkoH uses a domain-bearing profile of **10 broad / 26 narrow / 77 detailed fields (113 categories total)**, rather than a flat “26 ISO-based domains” list.

The full ISCED-F classification itself contains 11 broad / 29 narrow / about 80 detailed fields; EkoH excludes generic/unknown/special coding buckets from default expertise scoring. See `EkoH - Expertise Taxonomy (ISCED-F 2013).md`.

## Expertise

Expertise is domain-bounded. A score in one domain does not create universal authority in another.

The current scoring service normalizes evidence axes to `0..1` and computes a domain score. Absence of expertise is neutral, not negative merit.

## Skills extension: ESCO and Kristal EkoH — current implementation (GC4)

ESCO 1.2.1 (28 languages) and ontology 2.0.0 are byte-pinned reference sources. The versioned `ekoh_catalog` PostgreSQL catalogue uses explicit `public` routing, independent of EncyKlopedia, Skope and Wikidata. Typed occupations, know-how and knowledge, lexical search and versioned relation navigation are available. Direct/indirect CITE-F candidates, ETF occupation context and deterministic enriched candidates remain reference correspondences, not evidence or expertise credit. Real RDF import/replay and reference SQL were qualified locally.

Mon EkoH (`/ekoh/personal`, current World context) implements the following distinct layers:

1. Private experiences (organization, department, role, period, task, contribution, outcome) and explicit ESCO references.
2. Private competence declarations, linked experience revisions, self-assessed valuations and unverified source citations. Arketype PRF-24/GA and Orgo GB contracts are validated as candidates/references, not native proof admission.
3. Versioned semantic correspondence to actual installed CITE-F codes, with published/derived/AI provenance kept separate.
4. Explicit Expertise Lens with scale, method, mapping, recency and quality/mastery/frequency weights. Absence is not zero; task complexity is not mastery.
5. On-demand reproducible personal readings and authorized person discovery. Exact-reference search does not require a score; domain/threshold search requires paired discovery and calculation grants. No private profile index or persisted derived score.
6. Independent application lenses, including Smart Vote. No automatic flow from the new dossier to `UserExpertiseScore` or Smart Vote.

Consent is named-recipient, field-, purpose-, revision-, WorldRelease- and time-bound; optional exact organization scope requires membership. Consultation, discovery, calculation and Smart Vote are independent; Smart Vote processing is inactive. The server filters before grouping/count/rank/page, retains authorized provenance and respects pseudonym/anonymous settings. No public default, staff bypass, group or inter-World sharing. Physical clone exclusion keeps the three private models in their origin release (target tables empty). Revocation affects subsequent reads, not copies already received.

The focused campaign passed through GC3c; real browser, native Kristal admission, verified external assertions, Konfid and production deployment/export assurance remain open. See [implementation plan](EkoH%20-%20ESCO%20and%20Kristal%20EkoH%20-%20Implementation%20Plan.md), [technical specification](EkoH%20and%20Smart%20Vote%20-%20Technical%20Specification.md) and [qualification ledger](../QUALIFICATION_STATUS.md).

Ce service utilise la classification ESCO de la Commission européenne.

## Context analysis

The current code correctly treats AI-assisted contextual analysis as a proposal/analysis record. It does not directly mutate authoritative expertise scores.

## Privacy and rating access

Identity confidentiality and rating visibility are separate.

For **legacy rating disclosure only**, `resolve_rating_access()` is the server-side authority and resolves:

1. self;
2. staff;
3. scoped access grants;
4. public policy;
5. deny.

## Relationship to Smart Vote

```text
EkoH context
   ↓
explicit snapshot / current contextual input
   ↓
Smart Vote lens
   ↓
derived reading
```

EkoH supplies context. Smart Vote owns the reading. The source civic domain owns the source participation event.

The personal dossier instead uses `personal_scope`, `experience_consent` and purpose-specific projections; the legacy self/staff/public rating rules do not authorize private declaration access.
