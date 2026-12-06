# EkoH — System Overview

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

## Skills extension: ESCO and Kristal EkoH

**Implemented (lot 01):** standalone source preflight for ESCO classification 1.2.1 (28 languages, Turtle ZIP) and ontology 2.0.0 (RDF/XML). The official sources are preserved outside Git under a configurable root; the preparation machine uses `D:\Konnaxion\10_sources\esco`. Lot 02 adds a bounded RDF projection, a versioned shared PostgreSQL catalogue and a vocabulary search endpoint. The actual RDF projection, SQL migration, import and lexical lookup passed on disposable PostgreSQL after Fix01. Fix02 adds a reusable local projection cache and progress reporting; real World execution remains unqualified. No personal skills or sharing endpoint is implemented.

**Target:** EkoH provides versioned skill concepts, personal declarations, acquisition contexts, assessments and separately authorized, revocable discovery. CITE-F remains the expertise-domain taxonomy; ESCO identifies what a person can do. An ESCO assertion is not a merit score, verified evidence or Smart Vote input. A missing assessment is not negative merit. PRF-24 `kristal-ekoh` is an Arketype candidate design, not an admission protocol. Evidence, authority, subject identity and disclosure must be checked independently. Discovery is private by default and must be scoped to the resolved World, audience and purpose; score access is insufficient.

The catalogue is intended to work independently of EncyKlopedia, Skope and Wikidata. See [implementation plan](EkoH%20-%20ESCO%20and%20Kristal%20EkoH%20-%20Implementation%20Plan.md) and [qualification ledger](../QUALIFICATION_STATUS.md).

Ce service utilise la classification ESCO de la Commission européenne.

## Context analysis

The current code correctly treats AI-assisted contextual analysis as a proposal/analysis record. It does not directly mutate authoritative expertise scores.

## Privacy and rating access

Identity confidentiality and rating visibility are separate.

`resolve_rating_access()` is the current server-side disclosure authority and resolves:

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
