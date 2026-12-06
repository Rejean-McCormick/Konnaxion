# Konnaxion — Engineering & Qualification Status

**Evidence date:** 2026-09-15  
**Release line:** `v0.8.0`  
**Qualification state:** remediation in progress; not all engineering qualification gates are green.

> **Chronology notice (2026-10-27 snapshot review):** the PASS/WARN/FAIL matrix below is **historical diagnostic evidence from 2026-09-15**, not a fresh qualification of the supplied October code. The implementation includes additive Tandem security hardening documented on **2026-10-18** in [`TANDEM_TOUR_KONNAXION_2026-10-18.md`](TANDEM_TOUR_KONNAXION_2026-10-18.md): `COMMON_OIDC_ALLOW_AUTO_SIGNUP=false` blocks implicit OIDC registration, independently of local registration, and optional `IK_ORGO_ALLOWED_ORGANIZATION` restricts IK Org scope before persistence. Source/test locations include `backend/config/settings/base.py`, `backend/konnaxion/users/tests/test_tandem_oidc_guard.py`, `backend/konnaxion/ethikos/tests/test_tandem_ik_organization_scope.py`, and `tools/tandem_tour/tests/test_guard_contracts.py`. **These are code-presence findings, not rerun test results or deployment attestation.** Run a new isolated qualification campaign before changing the September FAIL/WARN/QUALIFIED verdicts.


## Managed runtime evidence — 2026-12-01 / 2026-12-02

Scope: operator PowerShell output, not a fresh full KonnaxionDiag/SecurityDiag campaign. The sibling Capsule Manager has five installed corrective overlays; Windows focused suites passed 107, 175, 148 and 160 tests respectively (overlapping). Capsule `konnaxion-v14-demo-2026.12.01`, version `2026.12.01-demo.2`, was built, strictly verified and imported/extracted. SHA-256 `9119CFB88F0779633A15EA72A067318538E8D935F27FE53DF0E2275B100EF2B6`. Direct update returned `recovery_required`; verified backup `demo-001_20261202_165824_pre_update` retained. Compose points to target, but all eight original containers remained; old Celery Beat still failed authentication. The application database had zero application tables and no `django_migrations`; the 878-byte dump catalogue had zero tables/data entries. This is not proof of historical data absence or a tested restore. Pydantic path-type failure reproduced on Windows and the latest fix passed 160 tests; actual activation, migrations, SQL authentication, stability, persistence and restore rehearsal remain unqualified. No September verdict is promoted. See sibling Manager `docs/QUALIFICATION_2026-12-02.md` for detailed evidence and recovery constraints.

## Purpose

This document is the evidence ledger for current implementation and qualification status. It does not replace the architecture specification. Architecture documents define intended ownership, boundaries, contracts and invariants; this document records what the current code and diagnostics actually demonstrate.

Konnaxion no longer publishes a single aggregate “engineering maturity” or “RC readiness” percentage unless the denominator and calculation method are committed with the evidence. The earlier September 8 percentages are retained only as historical assessments and are not current release claims.

## Status vocabulary

Use these labels consistently:

- **Implemented** — executable code exists for the stated capability.
- **Qualified** — the relevant automated/runtime gate passed in the cited evidence run.
- **Preview** — usable surface exists, but the complete authoritative backend/domain contract is not closed.
- **Deferred** — intentionally outside the current implementation scope.
- **Historical** — retained documentation or design material that is not current authority.
- **PASS / WARN / FAIL / SKIP** — diagnostic verdicts from the named tool. Do not translate a WARN/SKIP into PASS.

Feature lists in the root README describe product scope unless a qualification claim is explicitly attached to them.

## Current qualification snapshot

### LevelUpDiag — full campaign

The 2026-09-15 full campaign covered N00 through N11.

| Level | Domain | Current result | Evidence interpretation |
|---|---|---:|---|
| N00 | Control & Discovery | PASS | Target/toolchain discovered. |
| N01 | Repository & Static | PASS | Required repository surfaces and Git status checks passed. |
| N02 | Backend / Django / DB | PASS | Django system check, migration-drift check and platform smoke passed. |
| N03 | Frontend / Next | FAIL | TypeScript, Jest and Next build passed; ESLint failed. |
| N04 | API Contracts | PASS | Backend/frontend endpoint scans, OpenAPI tests and common-auth contract checks passed. |
| N05 | Runtime & Browser | PASS | Local backend/frontend startup, ethiKos seed and Playwright smoke passed. |
| N06 | Jobs / Redis / Celery | PASS | Celery task tests passed; optional live job probe is not configured. |
| N07 | Security & Auth | WARN | Django deploy check and auth-policy tests passed; Capsule Manager security-gate unit tests had 2 failures / 40 passes. |
| N08 | Capsule Local | PASS | Manager repo, healthcheck source and instance-state tests passed; no capsule file was configured for hashing. |
| N09 | Deployed Runtime | PASS* | DNS/HTTP reachability probes ran; deep remote diagnostic was not configured. See probe-semantics note below. |
| N10 | Deep Scan | WARN | Frontend full-scan and full backend pytest were not fully green. |
| N11 | Correlation & Triage | FAIL | Correlated failure is driven by the current frontend qualification failure. |

#### Current LevelUpDiag remediation items

1. **Frontend lint gate:** the current frontend has one ESLint error plus warnings. N03 is correctly non-green until these are resolved.
2. **Jest fail-open path:** `frontend/tools/full-scan.ps1` still invokes Jest with `--passWithNoTests`. The qualification path should fail when the unit-test suite disappears.
3. **Full-scan orchestration:** N05 proves the local runtime + seeded Playwright flow can pass. The N10 full-scan invokes the smoke configuration without reproducing all N05 backend/seed preconditions, so the full-scan should be made self-contained rather than weakening browser coverage.
4. **Backend full suite:** the N10 run reported **146 passed / 7 failed**. Failures are concentrated in EkoH and TeamBuilder and include missing database relations. Pytest currently defaults to `--reuse-db`; a release qualification should rebuild a clean test database before these failures are classified as independent product defects.
5. **EkoH schema-aware tests:** EkoH uses the dedicated `ekoh_smartvote` PostgreSQL schema and exposes `ekoh_smartvote_db_scope()`. Older EkoH model/service tests should use the same schema scope or a common fixture.
6. **Capsule Manager gate tests:** 2 of 42 security-gate tests fail around `secrets_not_default`. This is a local gate/test alignment defect even though the deployed SecurityDiag runtime-isolation/security-gate level currently passes.
7. **N09 semantics:** a configured URL returning HTTP 404 was classified as a successful remote probe. Until the probe distinguishes reachability from endpoint validity, N09 PASS should be read as reachability evidence, not proof that every configured application route is valid.

### SecurityDiag — release campaign

The 2026-09-15 `release` campaign produced:

| Level | Domain | Result | Notes |
|---|---|---:|---|
| S00 | Diagnostic Integrity | PASS | Diagnostic integrity checks passed. |
| S01 | Target & Security Context | WARN | Network execution was enabled for the explicit remote/external checks. |
| S02 | Repository Secrets & Artifact Hygiene | WARN | Local untracked environment/secret material was detected for review; it was not reported as tracked release content. One oversized untracked `tsconfig.tsbuildinfo` was not content-scanned. |
| S03 | Supply Chain, Capsule Integrity & Automation | WARN | Some image declarations are not immutably pinned; declared `pnpm audit` / `pip-audit` checks are disabled. |
| S04 | Application Production Security | PASS | Production application-security checks passed. |
| S05 | Clean Host & OS Baseline | PASS | Host baseline checks passed. |
| S06 | SSH Hardening | PASS | SSH hardening checks passed. |
| S07 | Firewall & Listening Ports | PASS | Firewall/listener checks passed. |
| S08 | Docker & Capsule Runtime Policy | PASS | Runtime/container-policy checks passed. |
| S09 | Runtime Isolation, Agent & Security Gate | PASS | Agent/runtime isolation and deployed security-gate evidence passed. |
| S10 | Secrets & Filesystem Permissions | PASS | Remote secret/file-permission checks passed. |
| S11 | Persistence & Incident IOC Scan | PASS | Persistence/IOC checks passed. |
| S12 | External TLS & Attack Surface | PASS | External TLS/public-surface checks passed. |
| S13 | Backup & Recovery Evidence | FAIL | Latest backup evidence was ~71.82 h old against the configured 30 h freshness threshold. |
| S14 | Security Release Gate | FAIL | The combined gate failed because S13 was not release-acceptable. |

### Backup / restore policy

Backup freshness and isolated restore drills are **operational resilience evidence**, not a substitute for application, host, network or runtime security evidence.

For routine engineering/code qualification, Konnaxion does **not** require a fresh backup + isolated restore drill on every run. SecurityDiag's current built-in `release` campaign is intentionally stricter and still includes S13 in S14. Therefore:

- do not claim **“SecurityDiag S14 PASS”** when S13 is stale or missing;
- it is valid to state separately that **S04–S12 passed**;
- treat S13/S14 backup-related failure as an operational-release evidence gap unless another security level also fails;
- run a fresh backup/restore drill when the release process actually requires disaster-recovery evidence.

If the project later changes SecurityDiag so the standard engineering profile excludes S13, that policy change must be explicit in the tool configuration and documentation.

## Test taxonomy

Konnaxion uses several different test layers. They must not be collapsed into a single “frontend tests passed” claim.

| Layer | Primary mechanism | Intended evidence |
|---|---|---|
| Frontend unit | Jest | Isolated hooks/components/helpers. |
| Frontend component | Playwright Component Testing | Component behavior in a browser-like runtime. |
| Frontend/runtime smoke | Playwright smoke | Real routes and selected browser workflows against running services. |
| Delivery / golden path | Playwright delivery workflow | Cross-domain ethiKos → EkoH → Smart Vote behavior. |
| Harvest / targeted regression | Playwright harvest workflows | Broader selected platform regression coverage. |
| Backend unit/integration | pytest / Django test DB | Models, services, APIs, auth, tasks and platform smoke. |
| Engineering qualification | LevelUpDiag | Cross-layer build, contracts, runtime, test and deployment evidence. |
| Security qualification | SecurityDiag | Repo, host, SSH, firewall, Docker, Agent, TLS, secrets and release evidence. |

A green build does not imply a green unit suite; a green smoke run does not imply all unit/integration tests pass; a SecurityDiag host/runtime PASS does not erase a local Capsule Manager unit-test regression.

## Release-status rules

Public/current status text should follow these rules:

1. Do not publish a combined maturity percentage without a committed scoring method and denominator.
2. Do not call a historical validation result “current” after a newer diagnostic contradicts it.
3. Do not claim a full SecurityDiag release PASS when S14 is FAIL.
4. Report operational-resilience evidence separately from core application/security evidence.
5. Label preview/read-only/deferred surfaces explicitly and do not infer persistence or backend authority from UI presence.
6. Historical specifications may describe intended infrastructure or quality gates that no longer exist. They cannot override the canonical documentation order in `docs/README.md`.

## Current closure targets

Before describing the full engineering qualification as green:

- resolve the frontend ESLint gate;
- remove `--passWithNoTests` from the canonical full-scan path;
- make the full-scan browser phase reproduce its backend/seed prerequisites;
- run the backend full suite against a clean test database and fix remaining EkoH/TeamBuilder schema issues;
- resolve the two Capsule Manager `secrets_not_default` security-gate test failures;
- correct LevelUpDiag N09 so reachability and endpoint validity are separate claims;
- review S03 image pinning and optional dependency-audit policy according to the release assurance level actually desired.

OpenAPI/schema-generation warnings and optional deep probes remain visible qualification debt but should not be represented as implemented functionality failures unless their corresponding contract becomes release-blocking.

## Interaction Kernel qualification

Current LevelUpDiag and SecurityDiag evidence qualifies Konnaxion engineering/security surfaces only to the extent stated above. It does **not** by itself qualify the external Interaction Kernel profiles.

As of this documentation update, the Konnaxion-side IK implementation is present in the main product repository, while **cross-product integration qualification remains pending**. Treat the following as qualification work still requiring executable Konnaxion↔Orgo evidence:

- `governance.decision.execute/1.0.0`;
- `accountability.impact.publish/1.0.0`;
- immutable/read-model `DecisionRecord` emission;
- correlation/idempotency/durable delivery across the Konnaxion↔Orgo boundary;
- Runtime Pack activation delegation when kOA-Linux is present.

The recovered implementation provides executable product-side adapters (`DecisionRecord`, durable `InteractionEmission`, IK delivery, impact ingress and redrive) without a structural dependency on `Konnaxion_Worlds`. That is still not sufficient to mark Konnaxion↔Orgo IK-qualified: profile-level integration tests against the main Orgo runtime, including replay, conflict and redrive, are required.


## 2026-10-02 Kristal v7 / ecosystem alignment patch

A newer source-alignment patch is documented in `ALIGNMENT_STATUS_2026-10-02.md`. It updates the Kristal boundary to the supplied `7.0.0-draft.3.1` generation (while preserving v6 portable-state compatibility), pins Konnaxion_Worlds `0.3.6`, hardens several IK P0 product-side behaviors, and adds local static/contract checks.

This patch does **not** replace the dated September diagnostic campaign with a new full LevelUpDiag/SecurityDiag result. It also does not claim full IK/Orgo conformance because canonical IK schema/TCK assets and several external repositories required by the handoff were not supplied to this patch environment. See the alignment-status document for exact PASS evidence and blockers.

## 2026-12-03 — Local capsule runtime recovery evidence

The managed local `demo-001` instance was recovered using the six Capsule Manager source overlays, not manual runtime secret edits. Windows operator evidence: 184 targeted tests passed (13.34 s), 44 source/document fingerprints matched, capsule `konnaxion-v14-demo-2026.12.01` strictly verified and activated; eight services stable, SQL API/worker/beat 3/3, HTTPS loopback Host/SNI PASS. Schema initialized from zero application tables to 135 tables and 105 recorded Django migrations. The application-only restart and subsequent PostgreSQL-only restart both preserved the schema counts and bind mount, with 75-second stability checks. A fresh logical backup (`demo-001_20261203_024911_manual`) restored successfully in isolated PostgreSQL, with 135 tables and 105 migrations. This is not a whole-application restore or evidence of old business-data recovery.

References (operator reports): `qualification-Activate-20261202-210420-e792ae31.jsonl`, `qualification-Persist-20261202-212836-c728503f.jsonl`, `qualification-Closure-20261202-214731-2d84e6a4.jsonl` (console excerpt), `kOA-Docker-FinalDiag-20261203-104414.txt`. The latter records 8/8 Konnaxion services active for 13–14 hours. The Capsule Manager's `docs/QUALIFICATION_2026-12-02.md` contains the detailed dated evidence.

Scope: local managed-runtime incident closure only. Browser DNS/trusted TLS, complete application restoration, full engineering/security suites, public release admission and cross-product IK workflows remain separate qualifications. No historical full-suite failures are automatically cleared by this evidence. The cause of the common Docker Desktop incident remains unproven.

## 2026-12-06 — EkoH lot 01, targeted Windows qualification

Evidence: operator-provided PowerShell and GitSink output after applying lot 01, pushed on `main` as Konnaxion `7bc3b95`; related Arketype `6756b8f`. This is targeted local verification, not KonnaxionDiag, a managed capsule or a full regression campaign.

| Control | Reported result |
|---|---|
| `git diff --check` | 0 |
| `python -m unittest konnaxion.ekoh.tests.test_esco_source -v` (from `backend`) | 5/5, OK, 0.110 s |
| `python -m konnaxion.ekoh.catalog.esco_source --source-root "D:\Konnaxion\10_sources\esco"` | Exit 0; pinned bytes true, CRC checked true |
| GitSink | Commit and push successful |

Source: ESCO 1.2.1 classification, 173155846-byte ZIP, SHA256 `2f3d468ab42b9caea47fde4a39ef7e2638969254002d20958290c95477aa4b3f`; member `/esco-v1.2.1.ttl`, 795429662 bytes, SHA256 `b003edd850f32d61a11e4713611ed4ad2a87597b413238de647ca08f5e0eb272`. Ontology 2.0.0, 181218 bytes, SHA256 `65dc9b2cfd345f246a1e7bd3ee8688e2646f6f6042f1f587b552eb5d49b53360`, URI `http://data.europa.eu/esco/model`.

**Implemented and locally qualified:** source preflight only. The command explicitly reports `catalogue_imported: false` and `rdf_semantics: false`. No PostgreSQL migration/import, World isolation test, skills admission, revocation, discovery, UI test or Smart Vote regression was performed for lot 01. Skope live reader and semantic alignment remain independently unqualified. No prior diagnostic verdict is promoted. The documentation overlay does not rerun these tests or alter runtime behavior.

## 2026-12-06 — EkoH lot 02, reference catalogue implementation

Evidence: reconstructed Konnaxion snapshot plus lot 01 code and documentation patches; the official ZIP was parsed with RDFLib 7.5.0 into a bounded SQLite projection, followed by validation of required description links and association endpoints/references. 10/10 focused offline unittest tests (5 source, 5 projection) passed; Python compilation passed. The projection report accompanies the update pack. Real counts: 19,077 concepts, 14,257 skill revisions (13,939 released / 318 obsolete), 3,046 occupations, 1,110,220 terms, 487,602 descriptions, 1,302,271 URI edges, 120,374 associations, 28 skill languages. Zero duplicate preferred-label language groups, missing mandatory descriptions or unresolved associations. 62,440 edge targets outside the selected projection; full RDF graph validation is not claimed.

At initial lot 02 preparation (superseded for disposable PostgreSQL by the operator evidence below), implemented but not yet qualified on PostgreSQL: `ekoh_catalog.0001_initial`, transactional COPY import/replay/activation, explicit qualified SQL reads and vocabulary endpoint. Four disposable-PostgreSQL integration tests are supplied (not run in preparation environment). Django/psycopg and a PostgreSQL server were unavailable; no Django migration check, real database import, API request, real World test or full regression executed here. The sibling Worlds snapshot version is 0.3.7 but `scripts/check_worlds_dependency.py` fails its tree digest (`e0b298b5b22fc3a485e1a73650ef224b3b246bf8bbcbe3be01fdf5cad483af41` vs `fa9a3e5801eb2d41c06aa79ab340011cde5d7fc67850506d124593a97b38df85`); this is a snapshot observation, not a verification of the live sibling installation. Do not weaken or update the lock to claim qualification. Recheck the pinned dependency before real World tests. No personal data, score, CITE-F fixture or Smart Vote behavior is modified.

## 2026-12-06 — EkoH lot 02, Windows operator evidence and Fix02

Operator console evidence: Python 3.12.13, uv 0.10.9, RDFLib 7.5.0, Django 5.2.17, psycopg 3.2.12, Docker 29.7.2. Ten offline tests passed. The first disposable PostgreSQL run migrated successfully but exposed a retained SQLite cursor on interrupted COPY (`database is locked`, WinError 32). Fix01 explicitly closes the cursor before the connection. Subsequent run: 10/10 offline tests and 4/4 PostgreSQL integration tests passed (1.180 s for SQL tests); migration consistency reported `No changes detected`, and migration `ekoh_catalog.0001_initial` succeeded.

The same qualification run imported and activated ESCO 1.2.1 in a disposable PostgreSQL database: 19,077 concepts, 1,110,220 terms, 487,602 descriptions, 1,302,271 edges, 120,374 associations, exactly matching the earlier RDF projection. Search `entretenir des equipements mecaniques` returned the French preferred exact match `http://data.europa.eu/esco/skill/8efb6150-2c43-4109-b3cd-41c3451698ea`. The script reported completion (disposable database only). No production import, real World runtime or personal-data test was performed.

Fix02 adds progress output, locally verified reusable SQLite projection, seven synthetic cache tests and an updated operator qualification script using uv when needed. 17 targeted offline tests passed in the preparation environment; this is not evidence of the new cache path against PostgreSQL or the full official RDF. Windows Fix02 real import/replay and pinned Worlds integration remain to be qualified. The existing projection format and SQL schema are unchanged.
