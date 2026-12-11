# Konnaxion — Engineering & Qualification Status

<!-- ekoh-local-20261210:begin -->
## Operator evidence — EkoH local catalogue and FakePlant (2026-12-09 / 2026-12-10)

**Focused local evidence only**, detailed in [consolidated implementation and operations note](EkoH%20Smart%20Vote/EkoH%20-%20Local%20Catalogue%20and%20FakePlant%20-%202026-12-10.md).

- SQLite build: complete five-table parity, integrity and references, 18 local searches; 252,268,544 bytes, pinned SHA-256. Six-language catalogue read checks, 35 comparative cases in disposable PostgreSQL/SQLite and HTTP consent test reported PASS.
- Installed reader: canonical enrichment rebuilt, local settings activated, six-language camera labels, 25 relations, indirect/published candidate states PASS. Existing PostgreSQL catalogue storage not removed.
- FakePlant six active release schemas PASS (132–137). Playwright discovery on release 132 PASS: 5/6/5, target visibility false/true/false. This proves the bounded simulated discovery route, not global browser qualification nor a native Kristal import.
- 44 historical release plans, disposable PostgreSQL rollback/UUID/CITE-F 52+61/replay PASS; pilot 69 applied and replay already_ready. No blanket completion assertion.

Earlier GC4 and global diagnostic verdicts are historical within their named scope. No production, external transfer, full-suite or delivery lock promotion claimed.
<!-- ekoh-local-20261210:end -->

**Evidence date:** 2026-09-15  
**Release line:** `v0.8.0`  
**Qualification state:** remediation in progress; not all engineering qualification gates are green.

> **Chronology notice (2026-10-27 snapshot review):** the PASS/WARN/FAIL matrix below is **historical diagnostic evidence from 2026-09-15**, not a fresh qualification of the supplied October code. The implementation includes additive Tandem security hardening documented on **2026-10-18** in [`TANDEM_TOUR_KONNAXION_2026-10-18.md`](TANDEM_TOUR_KONNAXION_2026-10-18.md): `COMMON_OIDC_ALLOW_AUTO_SIGNUP=false` blocks implicit OIDC registration, independently of local registration, and optional `IK_ORGO_ALLOWED_ORGANIZATION` restricts IK Org scope before persistence. Source/test locations include `backend/config/settings/base.py`, `backend/konnaxion/users/tests/test_tandem_oidc_guard.py`, `backend/konnaxion/ethikos/tests/test_tandem_ik_organization_scope.py`, and `tools/tandem_tour/tests/test_guard_contracts.py`. **These are code-presence findings, not rerun test results or deployment attestation.** Run a new isolated qualification campaign before changing the September FAIL/WARN/QUALIFIED verdicts.


## Managed runtime evidence — 2026-12-01 / 2026-12-02

Scope: operator PowerShell output, not a fresh full KonnaxionDiag/SecurityDiag campaign. The sibling Capsule Manager has five installed corrective overlays; Windows focused suites passed 107, 175, 148 and 160 tests respectively (overlapping). Capsule `konnaxion-v14-demo-2026.12.01`, version `2026.12.01-demo.2`, was built, strictly verified and imported/extracted. SHA-256 `9119CFB88F0779633A15EA72A067318538E8D935F27FE53DF0E2275B100EF2B6`. Direct update returned `recovery_required`; verified backup `demo-001_20261202_165824_pre_update` retained. Compose points to target, but all eight original containers remained; old Celery Beat still failed authentication. The application database had zero application tables and no `django_migrations`; the 878-byte dump catalogue had zero tables/data entries. This is not proof of historical data absence or a tested restore. Pydantic path-type failure reproduced on Windows and the latest fix passed 160 tests; actual activation, migrations, SQL authentication, stability, persistence and restore rehearsal remain unqualified. No September verdict is promoted. See sibling Manager `docs/QUALIFICATION_2026-12-02.md` for detailed evidence and recovery constraints.

## EkoH — current local qualification, GC4 closeout (2026-12-07)

The focused EkoH development workstream is complete through GC3c. Operator-local KonnaxionDiag v4.2.5 campaign `ekoh-validation`, run `20261208T005331Z-035c6f17` (December 7, 19:53–19:56 America/Toronto; December 8 UTC): **N00 PASS (0.5 s), N02 PASS (166.4 s), N03 PASS (34.6 s), N04 PASS (3.2 s)**. Evidence directory reported by the operator: `.konnaxiondiag/current` (mutable; preserve a run separately if needed). The final run summary is supplied evidence, not a new execution by the documentation author. GC3a campaign tests also passed 7/7 on the operator machine.

The permanent suite at `scripts/Test-EkoH.ps1` comprises 83 autonomous backend tests, 10 catalogue SQL, 22 dossier SQL, 6 HTTP/physical-clone PostgreSQL scenarios, 8 frontend contract tests and 6 frontend-to-Python payload validations (135 checks in those groups; inferred suite composition, not a separately printed final count). N02 uses a disposable local PostgreSQL 16 container; N03 includes TypeScript and FR/EN parity; N04 validates actual serialized commands. GC2f's detailed report recorded 9,772 leaves per language and 124 route keys. GC3b-Fix01 resolved POST parsing under session CSRF; no weakening of strict JSON or permissions. GC3c verifies physical absence of private rows in cloned targets and retention at source.

This PASS is **focused local regression**, not full Konnaxion/Worlds release qualification, production migration, deployed authentication (OIDC/MFA/proxy), browser E2E, native Kristal admission, Konfid integration or external export/backup assurance. No other product or historical release verdict is promoted. GC3d browser validation is deferred to global product qualification by owner decision; GC4 is documentation only. No further code lot in this workstream. See [C handoff](../status/2026-12-07-ekoh-c-handoff.md).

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

## 2026-12-07 — EkoH GC1a (Conversation C)

Operator Fix02 follow-up evidence (`Pasted text(20261206-212640).txt`, 2026-12-06): 17/17 autonomous and 4/4 PostgreSQL tests passed; no migration drift, official disposable import with unchanged counts, local cache published and verified, `imported` in 612.913 s and `replayed` in 9.135 s on the same database; French preferred exact search passed. GitSink subsequently reported commit `048327a` pushed to main. This does not qualify a production database or actual World.

GC1a extends the reference-only search and navigation, direct source knowledge-to-ISCED-F classification, and a coverage report over the SQL projection. Preparation: 21/21 autonomous tests (including four new pure resolver tests), Python compilation and Worlds ownership check passed. PostgreSQL/DRF and PowerShell are unavailable in the preparation environment; new SQL fixture test, official V02 and coverage, HTTP routing and actual Worlds are not yet qualified. No score task, scoring service, taxonomy fixture, migration, projection/cache identity, or Smart Vote code is changed. The Worlds lock remains unchanged; prior sibling digest mismatch requires a live recheck before real World qualification.


## 2026-12-07 — GC1a operator evidence / GC1b preparation

GC1a operator log `Pasted text(20261207-135549).txt`: 21/21 autonomous and 5/5 isolated PostgreSQL tests passed; Django check and migration consistency passed; verified cache reused for new disposable database import (103.993 s), replay (8.215 s), unchanged official projection counts. Real French search and V02 (`0413`, `score_eligible=false`) passed. Coverage: 3,219 released knowledge, 3,145 direct paths, 3,055 compatible, 74 missing, 90 unresolved; 10,715 released know-how. This is not HTTP or real World qualification.

GC1b preparation: 25 targeted autonomous tests passed, compilation passed. The bounded indirect path and coverage SQL, including negative cases and version isolation, require the operator's isolated PostgreSQL qualification; the source-record inspection is preliminary, not a replacement for SQL evidence. No score engine, projection, migration, taxonomy fixture or World engine change. Collector contract is a proposal; no scoring activation or personal admission. PowerShell and PostgreSQL execution are not available in the preparation environment. Actual World, HTTP and Smart Vote runtime regression gates remain open.

## 2026-12-07 — GC1b operator evidence / ETF first-pass preparation

GC1b operator log `Pasted text(20261207-150321)(1).txt`: 25/25 autonomous and 6/6 disposable PostgreSQL tests, checks/migrations passed, official projection counts unchanged, cache import 112.528 s and replay 10.384 s. Coverage: 3,650 released know-how with knowledge link, 3,603 with compatible path (2,909 unique/694 multiple), 47 unresolved, 7,065 no path; 93 essential and 5,457 optional semantic links. No personal expertise eligibility.

GC1-ETF preparation: PDF SHA pinned, C3/C5/C7 data transcribed and verified independently against extracted text (250 rows), 30 autonomous tests passed; C7 excluded from 2013 interpretation. New SQL fixture and real coverage pending operator qualification; no production, HTTP or actual Worlds qualification. No score, taxonomy, migration, cache, or Worlds engine change.

## 2026-12-07 — ETF operator evidence / GC1-enrichment preparation

ETF operator log `Pasted text(20261207-155442).txt`: 30 autonomous and 7 PostgreSQL tests passed, PDF SHA verified, no migrations pending, real disposable import with cache (116.471 s) and replay (9.976 s). 1,724 occupations with ETF context; 6,658 skills with existing GC1 path, 6,192 additional context only, 1,089 neither. No production, real HTTP or World qualification.

Second-pass preparation: source-derived reference enumerates all 13,939 released skills and 3,039 released occupations. 1,791 direct and 1,248 transitive ISCO unit links; 2,965 ETF context candidates, 3,038 professions with a signature. 12,004 skills with candidate codes (10,868 with a four-digit code), 1,928 context only, 2 generic tasks require context and 5 ambiguous types. 429 explicit AI candidate rules; no claim of expert-reviewed semantic correctness. 220 ESCO reference codes are retained separately from the scoring fixture. 35 offline tests, compilation and file overlay checks in preparation; eighth PostgreSQL fixture and exact SQL reproduction of the compressed reference remain pending operator execution. No taxonomy fixture, score, projection or cache change. No live HTTP, World or Smart Vote regression qualification.


## 2026-12-07 — GC1-enrichment operator interruption / performance fix

Operator evidence: 35 autonomous and 8 PostgreSQL tests passed, migration consistency passed, real cache import 109.296 s and replay 14.622 s. Full qualification interrupted in `fetch_indirect_rows` during indirect coverage: PostgreSQL active for more than 8 min 58 s, approximately one core, no blocking PIDs or wait event, then KeyboardInterrupt. Exact SQL reproduction of enrichment remains unqualified. Fix replaces the bulk multi-CTE join with two release-scoped reads and a deterministic URI join; single-concept query unchanged. Two new pure tests and SQL bulk/single parity assertion. Operator script analyzes reference tables after COPY, labels coverage stages and bounds report SQL statements. No change to candidate data, scores, migrations, or projection cache. PostgreSQL and PS7 validation of this fix remain pending.


## 2026-12-07 — GC1 Fix01 operator qualification / GC2 preview preparation

Operator evidence (`Pasted text(20261207-173848).txt`): 37 autonomous tests and 8 disposable PostgreSQL tests passed; Django check and migration consistency passed. Official cached import 148.864 s, identical replay 13.619 s; all five report stages completed. GC1 enrichment rebuilt from SQL with `sql_reproduction=identical`, SHA-256 `dee91dc2c46a0323849a885247e307ff47094a9047fa60e3597f03950bea086e`. 13,939 released skills, 12,004 with candidates, 10,868 with detailed candidates, 1,928 context only, 2 task-context required and 5 ambiguous. 3,039 ISCO-linked occupations, 2,965 ETF context candidates and 3,038 signatures. Source-derived and AI candidate correctness are not expert certification. No production import or personal score activation.

GC2 preview preparation: six pure unit tests passed for scoped candidate selection, duplicate native proof grouping, conflicting revisions, withdrawal precedence and strict normalized metrics. The internal helper is not a transport schema, admission authority, authorization service, ledger, or scoring policy. It is not connected to a runtime endpoint or scorer; caller must eventually verify native records and authorization under actual World scope. `_collect_metrics()` unchanged. Final GA/GB handoffs absent from available snapshot; actual admission, sharing, UI, integration and live two-World qualification remain open. No migration, data-plane or Smart Vote change.

## 2026-12-07 — GC2 Preview operator receipt / GA and GB consumer contracts

Operator GC2-Preview receipt: 6/6 autonomous tests passed, Worlds ownership passed, no database or score changed. GA handoff ZIP received (SHA256 `24aaa0e29a56ee5e2b844dc287acba7819dedbf65ebfb3787b29a17a07bfcfad`); GA Windows 14 targeted, 103 passed of 107 full-suite tests, 4 skipped. GB qualification/passation received (SHA256 `324bee8e07e814f3d5a9e9230184640004b79c371bc2798fa5d317d4e7f33529`); 32 unit, 37 PGlite passed (1 skip), 38 native PG passed. These are producer-side receipts, not a Konnaxion runtime integration test. GA is expressly a non-normative candidate/preview, not the pinned native Kristal v7 reader; GB current authorized task reads are not immutable historical retrieval.

GC2-Contracts preparation: exact GA 0.2 and excerpt 0.1 schemas and synthetic fixtures copied from handoff; 10 new autonomous test cases, 53/53 cumulative offline tests, compilation and Worlds ownership passed. Tests with a lookup double do not prove actual catalogue resolution. Two new SQL fixture tests and official catalogue resolution of six GA and three GB identifiers supplied, not yet executed in preparation (no Django/PG/PowerShell). Internal inspection only; no HTTP route, persistence, authentication, disclosure, score or native admission. Same-revision raw-byte identity, independent experience revision lineage, explicit withdrawal gate, subject binding comparison and exact authorized Orgo task revision comparison implemented as internal checks. World dependency live receipt still required. No new scoring policy or native identity mapping fabricated.

## 2026-12-07 — GC2-Contracts receipt and GC2a preparation

Operator `Pasted text(20261207-184921).txt`: GC2-Contracts applied (11 files), 53 autonomous and 10 disposable PostgreSQL tests passed, official import 94.018 s, five synthetic GA experiences, six GA and three GB resolved identifiers, one matching excerpt; `native_admission=false`, `share_authorized=false`, `score_eligible=false`. Worlds ownership PASS; version 0.3.7 installed, dependency digest mismatch previously recorded. Owner explicitly defers packaging/dependency fingerprints until delivery, not runtime isolation/security checks.

GC2a preparation: 59/59 autonomous tests (six new), Python compilation and Worlds ownership passed. Private local declaration model, migration and self-only scoped API implemented. Five disposable PostgreSQL/DRF tests prepared using actual Worlds scoped migrations and runtime with synthetic auth model/request fixtures; not executed in preparation (Django, PostgreSQL and PS7 unavailable). Production custom user, actual middleware, real Worlds, upgrade path and frontend remain unqualified. No live migration or personal data write. World clone physical-copy caveat is documented in the plan; no use with release publication/export of private rows until addressed by owner. Kristal native, consent, Lens scoring and Konfid runtime remain open; no change to existing scores or Smart Vote.


## 2026-12-07 — GC2a operator receipt / fixture cleanup correction

Operator `Pasted text(20261207-194838).txt`: preflight and 13-file application succeeded, 59 autonomous tests and 10 catalogue/contract SQL tests passed; Worlds ownership, Django checks and migrations through `ekoh.0004` passed. The first dossier scenario passed its test body but Django TransactionTestCase flush failed: the legacy `ekoh_smartvote.confidentiality_setting` FK references `public.auth_user`; subsequent setup failed on duplicate `fixture-owner`. Five dossier tests ran with nine errors overall; GC2a is not yet qualified. Fix01 changes only the disposable test fixture cleanup: remove temporary release schemas, make legacy auxiliary and public tables visible to the standard Django flush in a transaction-local search path, require both sides of the FK to be introspectable, and restore normal scope on exit. No production migration, grant, score, constraint, or Worlds runtime change. Operator rerun required; physical clone exclusion and full middleware qualification remain open.


## 2026-12-07 — GC2a Fix01 receipt / GC2b preparation

Operator `Pasted text(20261207-195728).txt`: Fix01 preflight and three-file application passed; 59 autonomous, 10 catalogue SQL and five private dossier SQL tests passed (74/74). Django checks, migrations and Worlds ownership passed. No production migration. Scope: disposable test identities and runtime/DRF fixture; not full middleware or clone export qualification.

GC2b preparation: private competence declarations and self valuations, exact ESCO type resolution, optional current experience revision linkage, unverified external assertion/source/evidence/validation references, GA candidate citation and internal authorized-read comparison. 66 autonomous tests (seven new) and Worlds ownership passed. Four additional SQL/DRF fixture cases prepared (nine dossier tests total); SQL, Django and PS7 not available in preparation. No external issuer authentication, native Kristal admission, actual third-party valuation ingestion, grant, score, or Smart Vote effect. The internal adapter is not a public admission path; real external trust binding remains open. Existing physical clone/export caveat extends to the competence table. No production data written.

## 2026-12-07 — GC2b receipt / GC2c preparation

Operator `Pasted text(20261207-201347).txt`: GC2b 13-file preflight and application passed, 66 autonomous, 10 catalogue SQL and nine dossier/competence SQL tests passed (85/85); Django check, migration 0005 consistency and Worlds ownership passed. Disposable databases only. No native third-party attestation qualification implied.

GC2c preparation: migration 0006 owner-issued exact-revision consent with named human recipient, explicit purpose/fields, mandatory start and expiration, optional existing organizational scope, terminal revocation, minimal recipient projections. Legacy rating disclosure unchanged. World resolver reused for both identities, no staff personal-data bypass. Five new pure tests, 71 cumulative autonomous tests, compile and Worlds ownership passed; five additional SQL/DRF fixture scenarios (14 dossier tests) prepared but not executed here (no Django, PostgreSQL or PS7). No score or Smart Vote activation, public profile exposure, source dereference, native admission or Konfid runtime. Real middleware/production custom user qualification still open; consent metadata itself is private and covered by the physical-clone/export caveat. Receipt expected 71 + 10 + 14 = 95 tests. Do not treat these prepared SQL tests as passed before operator receipt.

## 2026-12-07 — GC2c receipt / GC2d preparation

Operator `Pasted text(20261207-202435).txt`: GC2c preflight and 13-file application succeeded, 71 autonomous, 10 catalogue SQL and 14 private dossier/consent SQL tests passed (95/95). Django check, migration 0006 consistency and Worlds ownership passed. No production data, real middleware or clone/export qualification implied.

GC2d preparation: explicitly versioned `ekoh.expertise-lens/1` owner-only reading of currently authorized self-assessments. Exact method, scale, unit, scalar range or ordinal calibration, age cutoff, candidate mapping mode and Q/E/F weights are declared. One contribution per ESCO URI, latest admissible observation per axis, conflicting same-date measurements unresolved, all three axes required, equal-URI mean per exact installed domain, no automatic ancestor credit. Reuses the arithmetic extracted from the existing multidimensional scorer; no new canonical scoring engine, no legacy score writes, no recalc job changes or Smart Vote eligibility. Selection is bounded and re-authorized for each request, no derived cache. Returns source revision/consent refs, authorized valuations, mapping paths, normalized dimensions, policy/content digests and reading date. A self-assessed reading is not verified evidence nor a canonical score. No persisted Lens registry or reading archive yet. No external authority admission. Existing grant DTO activates only applicable private calculation permission, not rating publication. 78 autonomous tests (seven new) and Worlds ownership passed; three new SQL/DRF fixture tests prepared (17 dossier tests total), not run here. Expected 78 + 10 + 17 = 105. Django, PostgreSQL and PS7 unavailable in preparation. Real middleware, Kristal/Konfid, physical clone exclusion and integrated qualification remain open.

## 2026-12-07 — GC2d receipt / GC2e preparation

Operator `Pasted text(20261207-211857).txt`: GC2d 12-file preflight/application passed, 78 autonomous, 10 catalogue SQL and 17 dossier/consent/Lens SQL tests passed (105/105). Worlds ownership, Django checks and migration consistency passed, on disposable databases only. No native external admission or actual middleware qualification implied.

GC2e preparation: private exact-reference discovery and Lens domain filtering for named recipients in the current WorldRelease. Only current authorized projections are grouped, ranked, counted and paginated; no index of private profiles or cached scores. Explicit external competence calculation permission is now allowed, but domain search requires matching discovery permission for the same subject, resource, revision, recipient and optional organization scope. Owner self reading remains self-only; Smart Vote processing remains disabled. Anonymous subjects excluded; pseudonym subjects receive an audience/release-local opaque alias, not uid/username. Five new pure tests (83 cumulative) and Worlds ownership passed; four additional SQL/DRF scenarios prepared (21 dossier tests, 10 catalogue tests, 114 expected total). Python compilation and local overlay checks passed; Django/PostgreSQL/PS7 unavailable in preparation. No new migration, no real data writes, no delivery fingerprint check. No group/inter-World discovery, native verified assertions or Konfid runtime. Real-host middleware and physical clone/export exclusion remain open; discovery is not invitation/assignment or a certification decision.


## EkoH GC2f — Personal workspace (2026-12-07)

GC2e operator qualification: 83 autonomous, 10 catalogue PostgreSQL, 21 dossier PostgreSQL, 114/114; ownership PASS. GC2f adds `/ekoh/personal` to the existing Next.js / Ant Design EkoH navigation (FR/EN), with owner-only dossier editing, exact revision history, typed ESCO selection, evidence citations, self-assessments, scoped consent/revocation, two on-demand personal Lens readings and authorized discovery. `GET me/context/` exposes only the authenticated subject and exact active WorldRelease through `personal_scope`; no new identity directory, no migration. No personal query cache or browser persistence. Snapshots are not live results.

Preparation: 83 autonomous tests, 8 frontend serializer checks, six frontend payloads accepted by actual Python validators, isolated strict TypeScript check of contract helpers, TSX syntax, i18n and Worlds ownership PASS. Full project TypeScript compilation requires the installed frontend dependencies; browser, real HTTP/auth middleware and new PostgreSQL context scenario pending operator qualification. No native attestation, Konfid activation, audience groups or inter-World sharing. Existing physical private data clone/export issue remains open.


### GC3a — Permanent EkoH qualification entry point

`powershell` 7: `& ./scripts/Test-EkoH.ps1 -Suite All` runs the GC2f cumulative regression suite; the backend suite always uses a disposable local PostgreSQL container, the frontend suite uses installed dependencies, and the contracts suite checks actual frontend payloads against backend validators. No live import, deployment, migration, Git operation, or release fingerprint is requested. KonnaxionDiag campaign `ekoh-validation` delegates to these same suites in N02/N03/N04. GC2f operator report (2026-12-07): 83 offline, 32 PostgreSQL, 8 frontend and 6 payload checks passed; 9772 leaves per language, 124 route keys. The new orchestration remains to be qualified in the operator environment. HTTP with real middleware, browser workflows, physical private-data clone exclusion, native external evidence and Konfid remain open.


## 2026-12-07 — EkoH GC3b: HTTP integration gate (prepared, execution pending)

GC3a user-local evidence: KonnaxionDiag 4.2.5 `ekoh-validation` run
`20261207T232830Z-f69f16b7`, N00/N02/N03/N04 PASS; seven diagnostic tests
passed. The permanent runner now also executes `test_ekoh_http` under dedicated
`http_qualification_settings` in the same disposable local PostgreSQL 16
container. Existing 83 offline, 10 catalogue and 22 dossier SQL scenarios remain.

GC3b adds three integrated Django-client scenarios, with actual `users.User`,
DB-backed sessions, Django CSRF, DRF SessionAuthentication, real EkoH URLs,
Worlds resolver/middleware, and two schema pairs provisioned by Worlds. The
fixture mounts only the EkoH and Worlds runtime route modules on the canonical
and legacy path shapes, not the whole host URL tree. Its CSRF bootstrap endpoint
is fixture-only. Tests cover malformed input, denied requests, View As, private
response caching, source revision and consent changes, discovery, Lens reading,
no global fallback (including stale positive schema-readiness cache), and
unchanged existing Smart Vote weight and vote row counts after EkoH operations.
No mocked World access decision, forced DRF authentication, runtime injection,
real users, real source data, or production database access. Non-human existing
sessions are intentionally created by Django force_login to test dossier denial,
not to qualify the login policy. Migration-ledger identity/canaries are normal
World runtime requirements, not delivery artifact fingerprint checks.

Status: implementation prepared; Python compilation, 83 offline tests and
Worlds ownership check passed in the preparation environment. HTTP SQL tests
remain unexecuted there (Django/PostgreSQL unavailable). A successful local
KonnaxionDiag run is required before declaring GC3b qualified. This does not
qualify full host URL routing, external OIDC/MFA, reverse proxy, browser behavior,
physical private-data clone/export isolation, native Kristal admission, or Konfid.
No application behavior, migrations or Worlds source changed in this lot.


### GC3b-Fix01 — strict HTTP JSON parsing (local qualification pending)

User-local GC3b run `20261207T235028Z-35c4a307`: N00/N03/N04 PASS;
N02: catalogue 10/10, dossier 22/22, HTTP 2/3. The end-to-end
scenario failed at the first POST expertise reading with 400
`json_size_limit`, before consent or score evaluation. A valid small Lens
payload is not oversized. DRF session CSRF can access `request.POST`,
which invokes DRF parsing before the view reads the stream. The previous
manual second read can therefore observe an empty body. Fix01 registers a
strict bounded JSON parser on PrivateDossierView and reuses `request.data`
for all five JSON write/read commands. The original `parse_json` limits,
duplicate-key and nonfinite-number checks remain; no permission, consent,
Lens semantics, CSRF or database changes. Empty bodies remain refused.
Added a fourth HTTP scenario for both POST endpoints, including valid
session requests, missing CSRF, duplicate keys, nonfinite values, oversized
JSON and unsupported content types. Existing end-to-end assertions are
unchanged. Permanent KonnaxionDiag N02 runs the same test module, now four
HTTP scenarios. Runtime confirmation on user-local disposable PostgreSQL
is still required; this environment has no Django/DRF/PostgreSQL.


## GC3c — Physical clone row isolation (qualified in focused local campaign; see current GC4 entry)

GC3b-Fix01: user-local campaign `20261208T002857Z-84754d5f`, all four
levels PASS. GC3c changes the canonical sibling Worlds clone engine first,
then marks ExperienceRevision, CompetenceRevision and ExperienceConsent
as `worlds_clone_rows = False`. Their schemas are still provisioned normally;
no rows (including historical, withdrawn or revoked records) are transferred
by fork, snapshot, restore or rollback. Source rows remain untouched; the
private dossier of each new release starts empty. The host private dossier
refuses access with an older engine that does not expose the policy.
Two permanent HTTP-settings PostgreSQL tests exercise physical counts across
four clone paths, ordinary taxonomy copying, dirty targets and cross-plane FK
conflicts. No migrations or delivery locks. This does not purge pre-existing
physical copies, change the visibility of an existing release, or certify
external backups, raw SQL exports, arbitrary host seed fixtures or other
products' personal tables. Focused qualification passed in the GC4 evidence entry above. Before real personal data use, all clone-capable processes must be updated/restarted, and external backup/export and historical-copy controls addressed. Existing
release data remains scoped to its original release; no automatic migration.
