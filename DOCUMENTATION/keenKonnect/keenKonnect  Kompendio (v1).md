# keenKonnect — Kompendio (v1)

**The builder reference layer:** a curated repertory of **reference platforms** plus **versioned reference charts**, connected to projects and preserved as reproducible artifacts.

---

## 0) Where Kompendio fits

keenKonnect has three submodules:

- **Konstruct** — run the build (projects, tasks, coordination)
- **Stockage** — preserve the build (files, releases, bundles)
- **Kompendio** — guide the build (reference stack, charts, trust)

Kompendio does not replace external tools. It makes them **legible, comparable, and reusable** in a build workflow.

---

## 1) Purpose

Kompendio solves a practical builder problem:

**Which websites and platforms are actually part of the reference stack for this build, and can we trust them?**

It provides:

- a directory of reference platforms
- a trust and rating system backed by evidence
- **Reference Charts** (curated cheat sheets and summaries) that are versioned and publish-gated
- project attachment so references become part of execution, not just bookmarks
- exportable packs for offline use and reproducibility

---

## 2) What Kompendio is (in one sentence)

Kompendio is a **reference platform repertory** at the website/platform level that produces **builder charts** and **trusted reference stacks** you can pin to projects and export as packs.

Key point: it deals with **widescale reference sites** (the site as a “reference”), not random internal pages.

---

## 3) What Kompendio is — and is not

### Is

- A curated repertory of reference platforms at the website/platform level
- A publishing pipeline for charts and trusted reference sets
- A decision-support layer with raw scoring now and advisory scoring later
- A way to preserve what a team relied on for a build so decisions stay reproducible

### Is not (v1)

- A crawler or mirror of proprietary catalogs
- A replacement CAD tool
- A universal connector platform for every site
- A system that ingests full external inventories by default

---

## 4) Design principles (non-negotiables)

1. **Website-level objects**  
   Kompendio stores platforms and a handful of canonical entrypoints, not millions of internal pages.

2. **Mimic vs. Annex**  
   It should mimic useful patterns such as indexing, matrices, and curation without ingesting proprietary datasets. Open-source tools may be annexed later as sidecars when cleanly isolable and worth it.

3. **Evidence-first**  
   Every rating and chart must be backed by explicit evidence: links, docs, screenshots, exports.

4. **Fail-closed publishing**  
   If verification or review fails, it does not publish.

5. **Portability**  
   Outputs are exportable as versioned reference packs so projects can reproduce decisions later.

---

## 5) Scope (v1)

### Must-have deliverables

1. **ReferencePlatform Registry**  
   Create and edit platforms, tags, domains, types, and entrypoints.

2. **Capability Matrix**  
   Record formats, exports, APIs, auth, and stability notes.

3. **Multi-dimensional ratings**  
   Use vector ratings backed by evidence rather than simple stars.

4. **Trust states**  
   Draft → Reviewed → Trusted, with explicit promotion gates.

5. **Reference Charts**  
   Curated, cited, versioned charts with a review and publish pipeline.

6. **Project pinning**  
   Attach a Reference Stack and chart versions to a Konstruct project.

7. **Export / Import**  
   Package platforms, charts, and manifests into a **Reference Pack** with integrity checks.

### Explicit non-goals

- Automated crawling of internal pages or SKUs
- Copying proprietary databases
- Full-blown BOM ingestion from every external source

---

## 6) Integration layers (full map)

Kompendio has three integration layers:

1. **Core Konnaxion integrations** (always-on inside keenKonnect)
2. **Annexable open-source sidecars** (optional but first-class)
3. **External reference ecosystem** (mostly links plus metadata, not data mirroring)

### 6.1 Core Konnaxion integrations (always-on)

These are integrated because Kompendio depends on them to be useful:

- **Konstruct (Projects / Tasks)**
  - Attach Reference Stacks and chart versions to projects
  - Link tasks to charts or platforms (for example: “use chart X”, “order from catalog Y”)
- **Stockage (Repository / Artifacts)**
  - Store chart exports (PDF / MD / CSV), evidence snapshots, and versioned packs
  - Preserve “what we relied on” for a build so it stays reproducible
- **Identity + Permissions (RBAC)**
  - Control who can publish, review, and mark something Trusted
- **Search**
  - Make Kompendio usable at scale across platforms, stacks, and charts
- **Optional later: EkoH / Smart Vote**
  - Add an advisory-score layer while keeping a raw baseline visible

### 6.2 Annexable open-source sidecars (optional, explicit, supported)

These are supported sidecars, not core replacements:

**Identity & access**
- **Keycloak (OIDC)** — unify login for sidecars if self-hosting

**Storage**
- **MinIO** or **SeaweedFS** — S3-compatible object storage for artifacts, packs, and evidence snapshots

**Search**
- **OpenSearch** — indexing and retrieval across Kompendio entries and chart content

**Real-time docs (optional collaborative chart editing)**
- **HedgeDoc** / **Etherpad** / **OnlyOffice** / **Collabora** — collaborative editing as a sidecar, with outputs preserved back into Stockage

**Inventory / BOM (builder-grade parts management)**
- **InvenTree** — strong OSS candidate
- **Part-DB** — strong OSS candidate
- **PartKeepr** — legacy / archived, optional only if needed

Kompendio does **not** need to ingest full inventories in v1. It can:

- reference these tools as platforms
- optionally sync summaries later without becoming the inventory system of record

**CAD / geometry utilities (optional helpers, not CAD replacements)**
- **FreeCAD** (headless / CLI use) — conversion and export workflows
- **OpenSCAD** / **SolveSpace** — open design ecosystems to reference and optionally bundle templates from
- **Three.js-based viewer** — STEP / STL previews
- **IFC.js** or equivalent — BIM previews

### 6.3 External reference ecosystem (covered explicitly)

These are not sidecars. They are the platforms Kompendio inventories and rates. Integration is typically:

- **Link-only**
- **Structured metadata**
- **Evidence snapshots**
- **Export-format notes**
- **No mirroring of proprietary datasets**

Representative categories:

- **CAD / design platforms**
  - Cloud CAD ecosystems
  - Desktop CAD ecosystems
  - Open CAD ecosystems

- **Parts catalogs / procurement**
  - Industrial catalogs
  - Electronics distribution catalogs
  - Fastener, bearing, pneumatics, and hydraulics suppliers

- **CAD content libraries**
  - Manufacturer and aggregator libraries
  - Community libraries, flagged higher IP risk where relevant

- **EDA symbol / footprint sources**
  - KiCad libraries
  - SnapEDA-like sources (link-only unless licensed)
  - Octopart-like aggregators (link-only, with separate API / terms notes)

- **BIM object libraries**
  - BIM object platforms
  - National BIM libraries

- **Materials databases**
  - Materials databases
  - Manufacturer datasheets
  - Institutional and handbook references

- **Standards and handbooks**
  - Standards bodies
  - Engineering toolbox / handbook sites
  - Institutional references

---

## 7) Integration modes

Every platform or sidecar in Kompendio is assigned an **Integration Mode**:

- **Link-only**  
  Store the platform as a reference, with canonical entrypoints and notes. No data mirroring.

- **Evidence capture**  
  Store screenshots, docs links, exports, and other materials that justify ratings and chart claims.

- **Artifact pinning**  
  Attach a platform, stack, or chart version to a project and preserve artifacts in Stockage.

- **Connector (sidecar)**  
  Optional integration with an OSS system such as inventory, docs, storage, or search. The sidecar remains isolated.

This keeps “integrated tech” explicit without turning Kompendio into a crawler or terms-of-service risk.

---

## 8) Core objects (data model)

### A) ReferencePlatform

Website/platform-level object.

Fields:

- `id`
- `name`
- `canonical_url`
- `type` (CAD / Catalog / Standards / Materials / Reference / BIM / EDA / Library / Community)
- `domains[]` (mechanical, electronics, building, fabrication, etc.)
- `tags[]` (fasteners, bearings, sheet metal, welding, PCB, etc.)
- `access_model` (public / account / paid / API)
- `openness_class` (open-source / open-data / proprietary / mixed / unknown)
- `ip_risk_flag` (low / medium / high)
- `entrypoints[]` (2–10 URLs that matter at widescale)
- `capability_matrix`
  - formats
  - exports
  - API availability
  - auth type
  - known limitations
- `trust_state` (Draft / Reviewed / Trusted)
- `last_verified_at`

### B) Assessment

Evidence-backed review for a platform or chart.

Fields:

- `id`
- `platform_id` or `chart_id`
- `reviewer_id`
- `reviewer_context` (domain tags, role, optionally “used in project”)
- `scores{}` (0–5 per dimension)
- `evidence_links[]`
- `verification_state` (unverified / peer / expert)
- `timestamp`

### C) ReferenceChart

Builder chart.

Fields:

- `id`
- `title`
- `scope`
- `content` (tables, notes, summaries)
- `source_platform_ids[]`
- `claims[]` (each with citations)
- `version`
- `validation_state` (Draft / Reviewed / Published)
- `change_log`

### D) ReferenceStack

Curated set of platforms and charts for a build context.

Fields:

- `id`
- `name` (for example: “Metal Fab Starter Stack”)
- `platform_ids[]`
- `chart_ids[]`
- `intended_context`
- `version`

### E) Dispute / Revalidation

Quality-control object.

Fields:

- `dispute_id`
- `target_id`
- `reason`
- `counter_evidence[]`
- `status`
- `revalidation_schedule`
- `staleness_signals`

---

## 9) Ratings model (v1)

### Dimensions

Recommended rating dimensions:

- Reliability / correctness
- Coverage / completeness
- Practical usefulness in real workflows
- UX / findability
- Interoperability (formats / APIs / exports)
- Openness (license clarity / portability)
- Stability (longevity / predictable URLs)

### Outputs

- **Raw score** — simple aggregate
- **Advisory score** — reserved for weighted scoring later; in v1 it can use equal weights while keeping the schema ready for expert weighting

---

## 10) What Kompendio produces

### 10.1 Reference Platforms

For each platform, Kompendio makes explicit:

- what it is for
- what it covers
- how it plugs into workflows
- how open or stable it is
- its trust state: Draft, Reviewed, or Trusted

### 10.2 Reference Charts

These are the main working outputs:

- curated cheat sheets
- sourced and review-gated
- versioned so builds remain reproducible

Examples could include:

- fastener charts
- tolerance references
- materials comparison sheets
- CAD export compatibility charts

### 10.3 Reference Stacks

Curated sets of platforms and chart versions for a specific build context, such as:

- metal fab shop
- CNC build
- PCB + enclosure build
- timber build
- robotics build

### 10.4 Reference Packs

Versioned export bundles containing:

- selected platforms
- selected charts and versions
- evidence pointers or snapshots
- a manifest for integrity checks

---

## 11) Trust and publishing workflow (v1)

### 11.1 Rule of trust

**If it cannot be checked, it cannot be published as Trusted.**

Trust states are intentionally simple:

- **Draft** — proposed
- **Reviewed** — checked
- **Trusted / Published** — safe to reuse

### 11.2 Platform onboarding

1. Create Platform → **Draft**
2. Run auto-checks:
   - required fields present
   - canonical URL valid
   - duplicates checked
   - minimum capability matrix present
   - openness class filled
3. Submit for review
4. Reviewer action:
   - accept → **Reviewed**
   - reject → back to **Draft** with required fixes
5. Promote to **Trusted** only if evidence threshold is met

### 11.3 Chart publishing

1. Create Chart → **Draft**
2. Attach sources, claims, and citations
3. Peer review for accuracy, completeness, and license constraints
4. Publish → **Published** or fail closed back to Draft / Reviewed
5. Versioning rules:
   - never silently edit published charts
   - new versions create new immutable releases

### 11.4 Disputes and revalidation

Any Trusted platform or Published chart can be challenged with counter-evidence.

A challenge triggers re-review and may lead to:

- a new version
- a downgrade in trust state
- scheduled revalidation

---

## 12) Integration with keenKonnect

### With Konstruct

A project should have a **References** panel where users can:

- attach a Reference Stack
- pin specific chart versions
- link tasks to charts or platforms

Examples:

- “use chart X for drill sizes”
- “buy from catalog Y”

### With Stockage

Stockage preserves:

- chart exports (PDF / CSV / MD)
- evidence snapshots (screenshots, documents)
- release bundles (Reference Packs)

Published charts and stacks should be treated as artifacts that can be referenced by builds and releases.

---

## 13) Reference Packs (offline / export)

A **Reference Pack** bundle contains:

- ReferencePlatforms (metadata, entrypoints, capability matrices)
- Assessments (evidence links and scores)
- ReferenceCharts (content, citations, versions)
- Manifest (hashes and signature-ready structure)

Rules:

- import validates integrity before activation
- packs are versioned
- old packs remain usable for reproducibility

---

## 14) UI (v1)

### 14.1 Directory

Filters:

- domain
- type
- openness
- trust state
- access model

Sorts:

- raw score
- advisory score
- stability
- interoperability

### 14.2 Platform page

Shows:

- summary and entrypoints
- capability matrix (formats / API / auth)
- ratings breakdown with evidence
- trust badge, last verified date, and audit trail
- **attach to project** action

### 14.3 Chart page

Shows:

- chart content
- sources and citations
- version history
- validation state
- **attach to project** action

### 14.4 ReferenceStack builder

Allows users to:

- create stacks
- publish stacks
- attach stacks to projects

### 14.5 Review queue

Contains:

- items awaiting review
- disputes
- revalidation tasks

---

## 15) Definition of done for v1

Kompendio v1 is done when:

- you can add a reference platform with proper entrypoints and tags
- you can rate it with evidence rather than opinion
- you can publish a versioned chart through a review gate
- a Konstruct project can pin a Reference Stack and chart versions
- Stockage preserves the charts and evidence used in the build
- Reference Packs export and import with integrity validation
- the system clearly distinguishes link-only resources from annexable sidecars

---

## 16) Roadmap

- **v1:** registry, ratings, charts, trust workflow, project pinning, export packs
- **v1.1:** revalidation cadence, dispute UX, “used in project” attestations
- **v2:** selective OSS sidecars (inventory / BOM, collaborative docs, search and storage enhancements) with clean boundaries and limited summary sync only