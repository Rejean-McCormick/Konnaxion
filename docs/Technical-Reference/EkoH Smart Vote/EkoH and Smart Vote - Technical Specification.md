# EkoH and Smart Vote — Technical Specification

<!-- ekoh-local-20261210:begin -->
**Complément d’implémentation (10 décembre 2026).** [Lecteur ESCO SQLite et recherche FakePlant](EkoH%20-%20Local%20Catalogue%20and%20FakePlant%20-%202026-12-10.md) documente le mode local opt-in, les empreintes, la portée et les preuves. Ce changement de référence publique ne change pas le calcul ni le contrat Smart Vote, ni les tables privées.
<!-- ekoh-local-20261210:end -->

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

### 2.2 ESCO and Kristal EkoH extension — current state through GC3c

The EkoH-owned reference catalogue pins ESCO 1.2.1 and ontology 2.0.0, supports source preflight, RDFLib projection/cache, versioned `public` SQL storage, typed lexical and exact-URI lookup, bounded semantic navigation and direct/expanded/occupation/enriched candidate mappings. `import_esco --source-root PATH --work-dir PATH --apply [--activate]` verifies source and cache identity, serializes imports and activates only a requested version. The reference API (`catalogue/`, related/domain routes) never establishes personal competence or score. For version, language and status contracts see the [implementation plan](EkoH%20-%20ESCO%20and%20Kristal%20EkoH%20-%20Implementation%20Plan.md).

Reference query: GET `/api/v1/ekoh/catalogue/?q=...&locale=fr&version=1.2.1&limit=25&offset=0`. Retain the returned version for subsequent pages. Exact URI supports historical/obsolete concepts; lexical results use active concepts and typed filters. Lexical ordering is preferred exact, alternative exact, prefix, then URI. Display language fallback follows requested language/base language, English, then available source language; no invented translation. Unknown version 404, missing active catalogue 503, invalid query 400. Normal World data-plane routes reuse the EkoH reference URLs. The preflight command is `python -m konnaxion.ekoh.catalog.esco_source --source-root <path>` (from backend); it checks source identity, not semantic qualification.

The current personal extension implements owner-only experience and competence revisions, separate purpose-bound consent, on-demand Expertise Lens and named-recipient discovery, plus the FR/EN workspace. Migrations `ekoh.0004`–`0006` add the three private models. The current WorldRelease and real principal are resolved server-side; no staff/public rating bypass, no cross-release fallback. GA/GB candidate/reference validation is not native Kristal or Orgo proof verification. Expertise Lens is a declared interpretation, not a source fact or Smart Vote Lens. `tasks/recalc.py::_collect_metrics()` remains inactive for these inputs. No automatic canonical score write or Smart Vote effect.

GC2b–f API contracts below are cumulative: GC2e supersedes GC2c's self-only calculation rule for named external competence recipients with paired discovery grants; GC2d supersedes the early `processing_activated=false` status. GC3b-Fix01 uses a strict bounded DRF JSON parser and `request.data`, retaining session CSRF and rejecting duplicate keys/nonfinite values. GC3c excludes the three private models from physical World clone row transfer via Worlds' generic marker; targets are empty and originals retained. The host private scope fails closed with an older unsupported engine. See the [qualification ledger](../QUALIFICATION_STATUS.md) for the operator-local PASS and limits. No browser E2E, production deployment, native admission or Konfid assurance is implied.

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


### GC2b — owner-only competence declaration API

Same authenticated human + authorized WorldRelease runtime guard and no-store responses as GC2a. Migration `ekoh.0005_competence_revision` uses existing auxiliary provisioning. List `GET .../v1/ekoh/me/competences/?offset=0&limit=25`; detail `GET .../me/competences/<uuid>/[?revision=n]`; `PUT` detail with JSON `{"revision":1,"declaration":{...}}` or `{"revision":n,"withdrawn":true}`. Client UUID is declaration lineage identity only; owner is server-derived. New declarations may be independent of experience. Example declaration:

```json
{"format":"ekoh.competence-declaration/1","esco_release":"1.2.1","kind":"know-how","uri":"http://data.europa.eu/esco/skill/8efb6150-2c43-4109-b3cd-41c3451698ea","valuations":[{"dimension":"mastery","value_semantics":"ordinal","value_state":"known","value":"autonomous","method":"self-report","scale":"urn:example:scale:mastery","assessed_on":"2026-12-07","basis":"self_assessed","context":"Routine maintenance"}],"evidence_refs":["urn:example:proof:1"]}
```

Optional `experience` is `{ "experience_id": "<UUID>", "revision": 1 }`; optional `note`, `assertion_refs`, `provenance_refs`, `evidence_refs`, `validation_refs`, `candidate_citation` (`state_ref`, `state_revision`, `experience_ref`, `experience_revision`). Reference lists and valuations limited to 64 each, strict JSON and payload bounds. Valuation semantics follow GA 0.2 (local quality dimension added); a known value requires method and scale; unknown/not_measured/not_applicable/indeterminate excludes value. Local assessor is owner, `basis=self_assessed` only. The actual claim, contextual valuation, citation, source verification and derived reading remain separate.

Responses include `qualification=self_declared`, `citation_state` (not_cited/cited_unverified), `valuation_state` (not_measured/self_assessed), `experience_state` (not_linked/current_declared_experience/revision_changed/withdrawn/unavailable/competence_not_in_experience/not_applicable), `native_admission=false`, `source_verified=false`, `share_authorized=false`, `score_eligible=false`. Read-only historical revisions do not become live contributions. Invalid or missing current link fails 409 on write, even if an old revision exists; a replay may report a newly stale link. No staff bypass, cross-release fallback, external dereference, native registry mutation or score write. No public endpoint for imported authority claims. No actual source/issuer validation implied by matching a GA candidate. Targeted HTTP qualification passed in GC3b; full production qualification remains open.

### GC2c — private consent API and direct recipient reads

World-scoped EkoH prefix, same authenticated real human scope and `Cache-Control: private, no-store` as GC2a/b. Owner `GET me/consents/?offset=0&limit=25`, `GET me/consents/<grant_uuid>/`, `PUT me/consents/<grant_uuid>/`, `DELETE me/consents/<grant_uuid>/` (terminal revoke, not deletion; repeated revoke returns same timestamp). Example terms (dates illustrative):

```json
{"format":"ekoh.consent/1","resource_type":"competence","resource_id":"7419b329-6870-42d4-bbc1-21b8cbd3260e","revision":1,"recipient_id":123,"purpose":"consultation","fields":["kind","uri","valuations"],"starts_at":"2026-12-07T19:00:00Z","expires_at":"2027-01-07T19:00:00Z"}
```

Optional `organization_scope_id` references an existing active EkoH scope and requires both users' direct active memberships. No caller-supplied owner, World, release, authority or active status. No public/wildcard audience. Fields must contain `semantic_refs` for an experience or `kind,uri` for a competence, with catalogue release always included; discovery cannot add anything. Consultation allows selected `context,task,contribution,outcome,performance_state` for an experience or `note,valuations` for a competence. Processing allows `performance_state` or `valuations` respectively. Recipient=self remains required for Smart Vote and experience calculation; GC2e allows external named competence calculation with separate matching discovery consent. No external source links, embedded proof references, experience IDs in competence projection or arbitrary JSON path. Field groups (including context, semantic_refs, valuations) include their listed values; free text can reveal identities. Owner explicitly selects these fields. Server validates exact revision and linked experience state. Strict JSON; 201 created, 200 replay, 409 changed grant terms, 400 malformed, 404 unknown/foreign resource/grant/context, 403 invalid personal runtime, 503 missing/incorrect schema. Owner state `pending|active|expired|revoked|context_unavailable|resource_unavailable`; `processing_activated` is true only for the active self competence calculation with valuations described in GC2d; external competence calculation has `processing_requires_discovery=true` as described in GC2e. Owner list includes grant metadata only, not disclosure content.

Recipient `GET shared/discovery/<grant_uuid>/` or `GET shared/consultation/<grant_uuid>/` requires exact audience and fixed purpose from the route, not user-selected override. Returns `{grant_id,purpose,resource_type,revision,qualification,content,source_verified,score_eligible}` with minimal field projection and no identity; unauthorized, expired, stale or revoked -> 404. No bearer capability: possession of UUID alone is insufficient. Owner-only original routes remain owner-only. `authorized_projection(request, grant_id, purpose='calculation')` is internal and not a score authorization on its own; Smart Vote processing intentionally unavailable. No proof access; search and ranking are implemented separately in GC2e. Migration `ekoh.0006_experience_consent` uses existing scoped provisioning; deployment not executed. Targeted HTTP and physical clone qualification passed in GC3b–c; native trust remains open.

### GC2d — owner-only Expertise Lens reading API

`POST .../v1/ekoh/me/expertise-reading/` with `application/json`. Same authenticated human / exact WorldRelease / no-store scope. Example policy (illustrative calibrations, not universal expertise standards):

```json
{
  "format": "ekoh.expertise-lens/1",
  "name": "Lecture personnelle",
  "basis": "self_assessed",
  "mapping": "published_direct",
  "weights": {"quality": 30, "expertise": 50, "frequency": 20},
  "max_age_days": null,
  "scales": {
    "quality": {"method":"self-report", "scale":"urn:scale:quality", "semantics":"scalar", "min":0, "max":100},
    "expertise": {"method":"self-report", "scale":"urn:scale:mastery", "semantics":"ordinal", "values":{"guided":0.25,"autonomous":0.75}},
    "frequency": {"method":"self-report", "scale":"urn:scale:frequency", "semantics":"scalar", "min":0, "max":100}
  }
}
```

Each axis rule requires exact method and URN scale, semantics `scalar` with finite numeric min<max or `ordinal` with exact textual labels mapped explicitly to 0..1, optional exact `unit` (absence matches absence); no clipping or guessed units. Scalar values are linearly normalized within the chosen range; unknown/out-of-range/wrong semantics or incompatible method/scale/unit do not produce measurements. Q uses explicit `quality`, E uses `mastery`, F uses `frequency`. All three are required, even when a weight is zero. Weights are integer 0..100, positive total, normalized. `max_age_days`: null or integer 1..36525; future dated measurements excluded. Mapping modes: `published_direct` exact single direct knowledge candidate; `published_expanded` also unambiguous published indirect know-how candidate with no unresolved/missing prerequisite-domain paths; `enriched_single` explicit acceptance of an exact single bundled code in the pinned enrichment, including unreviewed proposals when present (never verified expertise). All modes require actual installed code. No context-free mapping for ambiguous entries and no ancestor aggregation. Latest eligible measurement date per axis per URI; same-day conflicting normalized values make axis indeterminate. Complete URIs are averaged once per domain; original valuations and selected paths preserved, weights applied by shared EkoH arithmetic. No automatic task or experience frequency credit. No verified source admission.

The server selects at most 128 active owner-to-self calculation competence consents in exact current scope, rechecks runtime, context, revision, expiration, revocation and field selection via the existing consent service, and rechecks selected grants after computation. Above the limit -> 400, not a truncated score. Other purposes, other subjects, unavailable revisions and withheld valuations do not qualify. `processing_activated` on the consent owner DTO now signals active competence calculation permission with valuations for the private reader; not a published score or evidence qualification. Results contain `format=ekoh.personal-expertise-reading/1`, `scope`, `as_of` UTC date, `computed_at`, normalized Lens and `lens_sha256`, reference identity and installed code digest, policy aggregation identifier, authorized inputs with competence UUID/revision and grant ID, explanations (including mapping, axis states and selected measurements), domains with normalized metrics and score strings, normalized weights, `reading_sha256` (canonical snapshot excluding computed_at), and `qualification=self_assessed_interpretation`, `native_admission=false`, `score_eligible=false`, `persisted=false`, `smart_vote_eligible=false`. `state=interpreted|no_complete_input|no_eligible_input`; no null-to-zero conversion. Digest is a reproducibility identifier for a reading, not a delivery lock or source authenticity certification. Replaying identical current inputs, same policy/date/reference data gives identical reading digest; permissions are always live, no past-date authorization or replay of a revoked snapshot. No new DB tables, no legacy `UserExpertiseScore` write, no Smart Vote changes, no stored derived profile. No group access, public sharing or external native admission. Targeted host HTTP qualification passed in GC3b; full deployment/browser qualification remains open.

### GC2e — recipient-specific expertise discovery API

`POST .../v1/ekoh/me/expertise-discovery/` with `application/json`, same real-human, exact WorldRelease and `Cache-Control: private, no-store` guard. No arbitrary subject ID or caller-provided World, recipient, grant, valuation, score, visibility or authority. Example exact-reference request (illustrative concept URI):

```json
{"format":"ekoh.expertise-discovery/1","esco_release":"1.2.1","skill_refs":["http://data.europa.eu/esco/skill/8efb6150-2c43-4109-b3cd-41c3451698ea"],"locale":"fr","offset":0,"limit":25}
```

`occupation_refs`, `skill_refs` (know-how), `knowledge_refs` each optional array of 0–16 distinct exact active URIs of their type, default empty. `domain_codes` optional array of 0–16 distinct string codes of 2–4 digits present in the installed CITE-F taxonomy; no ancestor expansion. At least one reference or domain required. `lens` mandatory iff domains specified; exact GC2d Lens contract above. `min_score` optional finite JSON number in 0..1, only for domain queries; every requested domain must meet threshold. `organization_scope_id` optional positive existing scope identifier, filters grants by exact scope and checks membership via consent; inaccessible/unknown scope yields no matches, not a scope directory. `locale` optional BCP47-style language tag (default `fr`); catalogue resolver uses existing exact language / fallback labels and returns effective label language. `offset` 0..100000 default 0, `limit` 1..50 default 25. All criteria AND within a single person; multiple visible records may supply the different exact refs. Only other people with applicable discovery grants qualify; owner uses private dossier. One result per actual owner. For domain calculation, apply GC2d policy to the intersection of active discovery and calculation grants on the identical subject, competence UUID, revision and organization scope, to the same recipient. No inferred mastery from a declared experience, no unmeasured-as-zero, no legacy rating grant used. `calculation` permission for external competence recipient is newly allowed; consent DTO `processing_requires_discovery=true` in that case, `processing_activated` remains self-only. External experience calculation and Smart Vote recipient other than owner still refused. No new HTTP route reading raw calculation inputs. No persisted canonical score or Smart Vote use. A recipient with these paired permissions can use arbitrary valid Lens parameters and observe derived scores; UI must explain this consequence, including potential inference of selected measurements.

Response: `format`, pinned `catalogue` identity, requested normalized `locale`, `as_of` UTC date, `lens` or null and `lens_sha256` or null, `taxonomy`, `reference_labels` (queried references only, with `kind`, `uri`, `label`, `label_locale`; absent label explicit), `ranking`, `total` (authorized matched people), `results`, `next_offset`, `native_admission=false`, `score_eligible=false`, `smart_vote_eligible=false`, `persisted=false`. Each result has `person_key` opaque to caller, `identity` (`level=public`, user_id and display_name; or `level=pseudonym`, recipient/WorldRelease-specific alias, no user id/name), `matches` (matched kind/URI, self_declared, authorized source grant IDs, revision and type), `domains` (only requested, code, score string 0..1, self_assessed_interpretation, contributing URI, calculation/discovery grant IDs, source revisions and public mapping provenance). No raw valuations, other fields, evidence contents, issuer authority or arbitrary private profile. Anonymous subjects excluded. Pseudonym is not an anonymity guarantee against outside knowledge or deliberately shared references. Ranking: mean of requested domain scores descending then opaque key; no domains: opaque key only (no claim of relevance ranking). No result count for suppressed people; stable sort for unchanged live inputs, not a frozen page snapshot. Authorized direct discovery and consultation continue at their existing grant endpoints; no access to dossier detail via person_key. Missing/revoked/expired/unavailable grants are excluded prior to grouping, count and rank. A change detected during the read fails 409 `discovery_selection_changed`; retry using current permissions. Malformed or unresolved filters 400, invalid actor/runtime 403, missing schema/catalogue 503. Bound 256 authorized projections before calculation; excess 400 `discovery_visible_selection_limit`, no partial page. No limit on unauthorized rows used to truncate a result. No additional migrations. Targeted host HTTP qualification passed in GC3b; no full production or cross-owner native trust qualification claimed.


### GC2f — Frontend integration

Route `/ekoh/personal` (scoped by the existing World URL adapter) under the existing EkoH sidebar and dashboard. `GET /api/v1/ekoh/me/context/` uses `PrivateDossierView` and `personal_scope` to return `{owner_id, world_id, release_id}` with `Cache-Control: private, no-store`; no public identity enumeration. The frontend verifies this scope before mounting the workspace and does not render a persona workspace.

The UI uses existing GC2a–e wire contracts via `services/ekohPersonal.ts` and `_request`. `contracts.ts` serializes typed form data; backend remains the authority. Dossier IDs are generated in the browser on explicit create and reused for retry within a draft. Edits/withdrawal use exact next revision. Consent is explicitly confirmed, selected from an active record, with individual recipient ID and optional existing organization scope ID; no group consent. A recipient can read a known grant UUID. Discovery and Lens results are ephemeral snapshots, not cached or persisted. Personal Lens A and B have independently editable weights, method/scale rules, mapping policy and age; displayed results are server-calculated. Recompute both before comparing after data/consent changes. External valuation and proof references are not validated by the UI. No automatic influence on existing scores.
