# ethiKos — Kintsugi

## Canonical master document

**ethiKos** is Konnaxion’s unified civic deliberation and decision engine.
It is designed to turn noisy, emotional, fragmented participation into outputs that are **legible, auditable, contestable, decision-ready, and implementable**.

This document consolidates the strategy brief, the implementation plan, and the boundary/contracts notes into one canonical reference.

---

## 1. Executive summary

ethiKos is not just a debate module.
It is a **full-spectrum civic intelligence system** that combines:

- idea intake and early prioritization,
- consultation and consensus mapping,
- structured deliberation,
- collaborative drafting,
- formal decision protocols,
- accountability and execution tracking.

Instead of merging outside civic platforms directly into Konnaxion, ethiKos follows a **Kintsugi strategy**:

- **Mimic** when a pattern should become a native Konnaxion capability.
- **Annex** when a tool can remain an optional sidecar without becoming a second source of truth.

The result is a platform that can learn from the strongest civic-tech systems without inheriting unnecessary technical debt, license risk, or architectural fragmentation.

In practical terms, ethiKos turns Konnaxion into:

- a **consensus engine**,
- a **reasoning engine**,
- a **decision engine**,
- a **civic process engine**,
- and, optionally, a more formal **governance / assembly engine**.

---

## 2. Purpose and scope

This document defines:

- the **core principles** that keep ethiKos legitimate,
- the **pipeline** from Stage 0 to Stage 5,
- the **component boundaries** between Korum, Konsultations, Smart Vote, EkoH, and Drafting,
- the **source-platform inspirations** and how each is used,
- the **canonical objects and contracts** that preserve coherence,
- the **rules for lenses/readings and auditability**,
- the **Annex vs Mimic** integration model,
- the **recommended routes, naming conventions, and backward-compatibility rules**.

Normative terms in this document use **MUST**, **SHOULD**, and **MAY** in the usual architectural sense.

---

## 3. Core principles

### 3.1 Single truth, multiple readings

ethiKos preserves legitimacy by distinguishing between:

- **source events**, which are the canonical upstream facts,
- **readings**, which are explicit ways of interpreting or aggregating those facts.

This means the system MUST always preserve a visible baseline while also allowing additional lenses.

Definitions:

- **Baseline** = the canonical unweighted aggregation of recorded civic events.
- **Reading / Lens** = an explicitly declared transformation or aggregation of those events, such as cohort filtering or competence weighting.

The principle is simple:

- one truth for participation facts,
- many declared ways to read those facts,
- no silent manipulation between the two.

### 3.2 Mimic vs Annex

ethiKos does not absorb foreign platforms wholesale.
Instead, it decides whether a pattern should be **mimicked** natively or **annexed** as an optional sidecar.

#### Mimic

Use native re-implementation when:

- the source platform is heavy or opinionated,
- the license is restrictive or risky to merge,
- the stack is incompatible,
- the capability should become sovereign Konnaxion behavior,
- long-term architectural control matters more than integration speed.

#### Annex

Use sidecar integration when:

- the feature is modular and isolatable,
- the license is permissive,
- the integration can remain replaceable,
- the tool adds value without becoming a second authority.

### 3.3 No platform contamination

External systems MUST NOT become a second source of truth inside ethiKos.

That means:

- foreign tools do not write directly into canonical ethiKos core tables,
- sidecars are isolated behind adapters,
- derived results never overwrite source participation facts,
- the core platform remains sovereign.

### 3.4 Deliberation must become decision-ready

The purpose of ethiKos is not endless conversation.
It is to move from raw input to structured outcomes.
Every stage in the pipeline must produce reusable outputs that can feed the next stage.

### 3.5 Public legitimacy and traceability

Legitimacy requires more than counting votes.
The system should make it possible to see:

- what people said,
- how positions clustered,
- why they reasoned the way they did,
- what text was drafted,
- how a decision was made,
- and what happened afterward.

---

## 4. Architectural intent: many inputs, one reading layer

ethiKos can support many interaction modes, but those modes should converge into a shared interpretation layer rather than creating fragmented vote systems.
That interpretation layer is **Smart Vote**.

This architecture avoids a common failure mode in civic software: every module invents its own incompatible decision logic.

Instead:

- inputs may differ,
- participation formats may differ,
- workflows may differ,
- but outcomes should still be legible through a common reading layer.

This is not about giving one engine unchecked power.
It is about making different participation records comparable, auditable, and publishable.

---

## 5. Component boundaries (non-negotiables)

### 5.1 Ownership matrix

#### Korum (ethiKos) owns

- debate topics,
- arguments,
- stance scale and stance capture,
- moderation artifacts related to deliberation,
- canonical **stance events**.

Korum is the structured deliberation layer.
It turns reactions into reasons.

#### Konsultations (ethiKos) owns

- public consultations,
- citizen suggestions and intake,
- ballot capture,
- consultation result snapshots,
- impact tracking,
- canonical **ballot events**.

Konsultations is the public consultation and accountability layer.

#### Smart Vote (Kollective Intelligence) owns

- computation of baseline and additional readings,
- publication of outcomes,
- breakdowns and reading artifacts.

Smart Vote MUST remain **read-only on upstream facts**.
It computes from source events; it does not rewrite them.

#### EkoH (Kollective Intelligence) owns

- expertise context,
- ethics multipliers,
- domain vectors,
- cohort eligibility logic,
- snapshot and audit context.

EkoH is **not** the voting engine.
It is contextual intelligence used by declared readings when needed.

#### Drafting (ethiKos capability) owns

- proposal drafts,
- amendments,
- version history,
- rationale packets,
- references back to arguments, constraints, and suggestions.

Drafting should be sovereign and separately addressable.
It MUST NOT be buried inside Korum or Konsultations tables.

### 5.2 Write rules

To prevent tool capture and hidden authority shifts:

- foreign tools **MUST NOT** write to Korum or Konsultations core tables,
- Smart Vote **MUST** write only derived artifacts,
- EkoH context **MUST** be referenced, not treated as vote storage,
- any weighted or filtered outcome **MUST** be reproducible.

Canonical formula:

`Reading = f(BaselineEvents, LensDeclaration, SnapshotContext?)`

---

## 6. Smart Vote explained simply

Smart Vote is not a replacement for democracy.
It is a standardized **reading layer** that makes results easier to compare, inspect, and publish.

### 6.1 What Smart Vote stores

Every voting or stance event should be representable in a standardized way:

- **who** participated,
- **what object** they acted on,
- the **raw value** they chose,
- optional metadata such as region, role, language, or cohort,
- optional weighting information for readings that explicitly use it.

### 6.2 Baseline reading

The baseline reading is always available.
It is the default democratic interpretation:

- one person = one vote,
- no hidden weighting,
- universally understandable legitimacy.

Typical use cases:

- broad civic consultations,
- public referendums,
- high-trust public participation,
- any context where equal influence is the primary norm.

### 6.3 Additional readings

Additional readings are optional and must sit beside the baseline, not replace it.

Possible readings include:

- quality-weighted readings,
- competence-weighted readings,
- trusted participation readings,
- cohort-specific views,
- regional views,
- expertise-filtered views,
- language or role-based views.

### 6.4 Quality-weighted reading

Quality-weighted readings can be useful where competence materially affects interpretation.
They are appropriate when topics involve:

- medicine,
- science,
- engineering,
- safety,
- professional standards,
- high-risk governance decisions.

The purpose is not to silence anyone.
It is to increase signal resolution when the topic requires it.

### 6.5 Library of readings / cohort filters

ethiKos should support a clear library of filters and readings so communities can ask:

- What does the whole public think?
- What do local residents think?
- What do affected people think?
- What do domain experts think?
- Where do experts diverge from the broader public?
- Where do groups converge?

Examples of filters:

- region or jurisdiction,
- language,
- age band where appropriate,
- role,
- field of expertise,
- level of expertise,
- verified cohorts.

This helps avoid both extremes:

- purely popular outcomes with low competence,
- purely technocratic outcomes with low democratic legitimacy.

### 6.6 LensDeclaration requirements

Every non-baseline reading MUST have an explicit **LensDeclaration**.
A lens declaration should specify:

- allowed inputs,
- segmentation rules,
- weighting rules if any,
- required audit references,
- the relevant snapshot reference when EkoH is involved,
- a stable `lens_hash`.

### 6.7 Minimum fields per published reading

Each published reading SHOULD store at least:

- `reading_key`,
- `lens_hash`,
- `snapshot_ref` when applicable,
- `computed_at`,
- the relevant topic or consultation identifier,
- `results_payload` as a reproducible snapshot.

---

## 7. The unified ethiKos pipeline

ethiKos is a workflow kernel.
Each stage must produce outputs that can be reused downstream.

### Stage 0 — Intake / Idea intake and early prioritization

**Job:** gather many ideas quickly without chaos.

**What happens:**

- people submit ideas, issues, statements, and suggestions,
- the system normalizes and deduplicates submissions,
- lightweight prioritization identifies what deserves deeper work,
- rough scope, constraints, and stakeholders begin to surface.

**Outputs:**

- `ProblemStatement`,
- `IntakeQueue`,
- `TopicTags`,
- early prioritization signal.

**Patterns referenced:**

- Your Priorities for idea intake and community prioritization,
- All Our Ideas for pairwise ranking patterns.

**Why it matters:**

Without this stage, large-scale participation collapses into unusable noise.

### Stage 1 — Discovery / Consultation / Consensus map

**Job:** reveal the real landscape of opinion before deliberation turns into thread combat.

**Interaction rules:**

- minimal interaction burden,
- no reply-chain combat,
- no performative thread wars,
- participants can react to statements through lightweight stance patterns such as **Agree / Disagree / Pass**.

**What the engine produces:**

- clustered opinion maps,
- participant similarity groupings,
- bridge statements with cross-group appeal,
- divisive statements,
- candidate options,
- hard constraints and non-negotiables.

**Outputs:**

- `OptionSet`,
- `ConstraintSet`,
- optional `ConsensusMapArtifact`.

**Primary inspiration:**

- Polis-style consensus mapping.

**What Konnaxion adds:**

- multiple readings on the same consultation,
- cohort filters,
- auditable explanation of how results were produced,
- the ability to compare crowd topology with credibility topology.

### Stage 2 — Deliberation / Reasons over reactions

**Job:** capture the “why” in a structured form.

**Mechanics:**

- arguments are expressed as reasons, objections, and evidence,
- reasons can be stored as structured **Pro / Con** points,
- participants can evaluate reasons for strength or clarity,
- argument structure remains legible instead of collapsing into personalities.

**Outputs:**

- `ArgumentGraph`,
- `StanceEvents`,
- `ModerationLog`,
- summaries of strongest supporting and opposing reasons.

**Patterns referenced:**

- Consider.it for deliberation compression,
- Kialo-style argument mapping patterns.

### Stage 3 — Drafting / Turn consensus into text

**Job:** convert consultation and deliberation into decision-ready language.

**Mechanics:**

- collaborative drafting,
- amendment workflows,
- version history,
- citations back to arguments, constraints, and suggestions,
- transparent movement from issue discovery to draft text.

**Outputs:**

- `Draft`,
- `VersionHistory`,
- `Amendments`,
- `RationalePacket`.

**Primary inspiration:**

- Citizen OS collaborative drafting patterns.

### Stage 4 — Decision / Protocols and outcomes

**Job:** end the process responsibly and publish a clear result.

**Mechanics:**

- proposal cards or equivalent decision objects,
- time windows,
- selectable decision protocols such as consent, approval, ranked, or other fit-for-purpose methods,
- visible publication of outcomes,
- ability to show dissent and alternative readings.

**Outputs:**

- `BaselineResult`,
- `ReadingResults[]`,
- `DecisionRecord`.

**Patterns referenced:**

- Loomio-style decision lifecycle,
- LiquidFeedback concepts as an advanced optional governance mode.

**What Konnaxion adds:**

- equal-vote and weighted readings side by side,
- cohort and expertise views,
- stronger legitimacy because it becomes possible to show not only how many agreed, but who agreed under declared criteria.

### Stage 5 — Accountability / Process and follow-through

**Job:** prevent civic participation from ending as symbolic performance.

**Mechanics:**

- visible process phases,
- execution handoff,
- milestone and update pages,
- public tracking of what shipped, stalled, changed, or failed.

**Outputs:**

- `ImpactTrack` entries,
- execution handoff links,
- accountability snapshots.

**Patterns referenced:**

- Decidim participation workflows,
- CONSUL-style civic mechanics such as petitions and budgeting scaffolds.

### Optional module — Assembly / Parliament mode

**Job:** support formal meetings and institutional governance when required.

Possible capabilities:

- motions,
- agenda control,
- elections,
- meeting governance.

**Primary inspiration / optional annex:**

- OpenSlides.

---

## 8. Source platforms and how ethiKos uses them

This section records the main reference platforms and how their strongest patterns inform ethiKos.
These are inspirations, not a commitment to code-level merger.

### A. Polis — Consensus mapping

**Status:** Mimicked

**Patterns used:**

- Agree / Disagree / Pass interaction,
- opinion space mapping,
- participant clustering,
- bridge statement discovery.

**What ethiKos adds:**

- Smart Vote readings,
- cohort views,
- crowd topology vs credibility topology,
- analytics surfaced in Insights.

**Result:**

Computational consensus discovery instead of ordinary comment threads.

### B. Loomio — Decision protocols

**Status:** Mimicked

**Patterns used:**

- proposal lifecycle,
- time-boxed decision windows,
- consent / objection / approval flows,
- clear decision summaries.

**What ethiKos adds:**

- Smart Vote readings,
- stronger transition from deliberation to decision,
- explicit publication of protocol plus result.

**Result:**

Binding decision mechanics instead of endless discussion.

### C. Decidim — Civic process architecture

**Status:** Mimicked

**Patterns used:**

- consultation to drafting to voting to execution pipelines,
- public accountability timelines,
- modular participation workflows.

**What ethiKos adds:**

- integration into Konnaxion execution layers such as keenKonnect,
- governance dashboards in Insights.

**Result:**

Government-grade legitimacy scaffolding.

### D. CONSUL Democracy — Petitions and budgeting

**Status:** Mimicked

**Patterns used:**

- petition thresholds,
- proposal gating,
- participatory budgeting mechanics.

**What ethiKos adds:**

- Smart Vote readings,
- expert cohort filters,
- compatibility with the same reading layer as other modules.

**Result:**

Scalable civic legitimacy mechanics.

### E. Consider.it — Deliberation compression

**Status:** Mimicked

**Patterns used:**

- structured pro/con reasons,
- summarized rationale visualization,
- reflection-first interaction patterns.

**What ethiKos adds:**

- argument credibility context where declared,
- anti-troll interaction constraints,
- stronger path from reasoning to draft language.

**Result:**

Higher-signal reasoning rather than flamewars.

### F. Your Priorities — Idea intake and ranking

**Status:** Optional annex or selective pattern port

**Patterns used:**

- lightweight idea submission,
- community prioritization,
- early-stage filtering.

**Result:**

A fast ideation layer before deeper consultation or deliberation.

### G. All Our Ideas — Pairwise voting

**Status:** Annex or mimic depending on fit

**Patterns used:**

- pairwise idea ranking,
- popularity-resistant prioritization.

**Result:**

Better filtering before full deliberation.

### H. LiquidFeedback — Delegation and voting theory

**Status:** Mimicked conceptually

**Patterns used:**

- delegated voting logic,
- liquid democracy concepts,
- vote-flow mathematics.

**What ethiKos adds:**

- domain-specific delegation logic where appropriate,
- ethics-aware governance context,
- opt-in advanced mode rather than baseline default.

**Result:**

Scalable governance concepts for large populations.

### I. DemocracyOS — Policy debate UX

**Status:** Mimicked

**Patterns used:**

- proposal-centric discussion pages,
- clause-level or article-level review patterns.

**Result:**

More legislative-grade policy review workflows.

### J. Citizen OS — Collaborative drafting

**Status:** Mimicked

**Patterns used:**

- co-authoring proposals,
- structured discussion around draft text,
- versioning.

**Result:**

A smoother transition from consensus to final policy text.

### K. OpenSlides — Assembly and parliamentary mode

**Status:** Optional annex

**Patterns used:**

- motions,
- elections,
- formal meeting governance.

**Result:**

An optional parliament or assembly mode for institutional users.

---

## 9. Submodules and stable services

### 9.1 Konsultations

**Role:** intake, discovery, ballot capture, impact tracking.

**Stable services:**

- `public_consultation`
- `citizen_suggestion`
- `weighted_consultation_vote`  
  UI wording should instead describe this as **Smart Vote ballots + readings**.
- `consultation_result_visualization`
- `impact_tracking`

**Key rule:**

Konsultations stores **baseline ballots**.
Any weighted or filtered result is a **Smart Vote reading**, not a replacement for the canonical ballot record.

### 9.2 Korum

**Role:** structured debate, stance capture, argument structure.

**Stable services:**

- `structured_debate`
- `ai_clone_management` (optional, service-level)
- `comparative_argument_analysis` (optional, service-level)
- `public_debate_archive` (optional, service-level)
- `automated_debate_summary` (optional, service-level)

**Key rule:**

Korum produces stance and argument facts.
Smart Vote publishes readings of those facts.

### 9.3 Drafting

**Role:** proposal formation and textual refinement.

**Core capabilities:**

- draft objects,
- amendments,
- version history,
- rationale packets,
- citations back to debates, reasons, and suggestions.

**Key rule:**

Drafting should stay bounded and sovereign.
It should be separately addressable and replaceable.

---

## 10. Canonical objects and internal contracts

ethiKos should standardize a small vocabulary that every UI, service, and adapter can map to.

### 10.1 Canonical objects

- `Topic`
- `Option`
- `Constraint`
- `Argument`
- `StanceEvent`
- `BallotEvent`
- `Draft`
- `Amendment`
- `Version`
- `LensDeclaration`
- `Reading`
- `SnapshotRef`

### 10.2 Adapter-side objects for annexed tools

When a foreign tool is annexed, it should connect through adapter contracts rather than writing directly into core structures.

Minimum adapter objects:

- `ExternalArtifact` = append-only raw payload plus provenance,
- `ProjectionMapping` = external identifier to internal canonical identifier mapping.

Projection into canonical objects may happen through ethiKos services, but not by direct sidecar writes into core truth tables.

---

## 11. Annex and adapter model

When a tool is annexed rather than mimicked, the integration should follow these rules:

- the sidecar remains optional,
- the sidecar remains replaceable,
- raw foreign outputs are stored as external artifacts,
- projection into canonical objects is explicit,
- no dual truth is allowed,
- no direct DB writes into canonical ethiKos domains are allowed.

This keeps integrations useful without letting them capture authority.

---

## 12. Routes and public surfaces

Recommended routes:

- module hub: `/platforms/konnaxion/ethikos`
- operate layer: `/platforms/konnaxion/ethikos/kintsugi`
- reference placeholder: `/platforms/konnaxion/ethikos/kompendio`
- Korum: `/platforms/konnaxion/ethikos/korum`
- Konsultations: `/platforms/konnaxion/ethikos/konsultations`
- consultation hub: `/consult`
- decision layer: `/platforms/konnaxion/kollective-intelligence`

Naming conventions:

- UI text: **Smart Vote**
- code identifiers: `SmartVote` / `smartvote`
- URL form: `smart-vote`

---

## 13. Architectural integrity and stable stack assumptions

This upgrade does **not** require foreign codebases to be merged into the core stack.

Konnaxion remains centered on:

- Next.js on the frontend,
- Django on the backend,
- Postgres as the operational store,
- Celery for compute-heavy tasks,
- Insights dashboards for map and analytics views,
- a read-only analytics layer for derived views.

External systems are used either as:

- **methodology references** to mimic natively,
- or **optional sidecars** with strict boundaries.

They should be connected through APIs, mappings, and controlled integration surfaces rather than direct architectural merger.

---

## 14. Backward compatibility

This upgrade should be treated as a documentation and boundary upgrade first.

### MUST keep stable

- existing service code names where already in use,
- existing core tables and production routes,
- user-facing continuity between current modules.

### SHOULD add non-breaking extensions only

- audit fields for readings such as `reading_key`, `lens_hash`, and `snapshot_ref`,
- adapter objects such as `ExternalArtifact` and `ProjectionMapping`,
- drafting tables as a new bounded capability,
- new public documentation that clarifies component contracts.

### Minimal page updates

- the Kintsugi page should be the authoritative boundary and contracts reference,
- Korum and Konsultations pages should include short contract blocks that point back to Kintsugi,
- the ethiKos hub should stay user-facing while clarifying that Decision belongs to the Kollective Intelligence layer.

---

## 15. Why publish this plan before coding

Civic software often fails first at the architecture level, not at the interface level.

Publishing the plan early makes it possible to:

- challenge missing edge cases,
- improve legitimacy safeguards,
- suggest interoperability patterns,
- catch design errors before they become permanent debt,
- align internal and external collaborators before implementation hardens.

That is especially important for systems handling public reasoning, legitimacy, and decision formation.

---

## 16. Ethical positioning and public credit

ethiKos should be explicit about its inspirations.
It builds on ideas pioneered by platforms such as:

- Polis,
- Loomio,
- Decidim,
- CONSUL Democracy,
- Consider.it,
- Citizen OS,
- LiquidFeedback,
- DemocracyOS,
- All Our Ideas,
- Your Priorities,
- OpenSlides.

The correct posture is not “clone.”
It is **orchestrator, synthesizer, and sovereign implementer**.

Konnaxion should present ethiKos as:

- an orchestrator of the strongest democratic and deliberative innovations,
- a platform that gives loud public credit where patterns originated,
- a system that learns from civic-tech pioneers without dissolving into platform sprawl.

---

## 17. Outcome: what Konnaxion becomes

With ethiKos in this form, Konnaxion becomes:

- a **consensus engine** for discovering cross-group common ground,
- a **reasoning engine** for making disagreement legible,
- a **drafting engine** for translating deliberation into text,
- a **decision engine** for publishing protocol-based outcomes,
- a **civic process engine** for tracking implementation and accountability,
- and, optionally, a more formal **governance OS** for assemblies and institutional use.

In short, Konnaxion becomes a full-stack platform for collective intelligence, democratic legitimacy, and real-world decision-making.

---

## 18. Appendix — sample public presentation of multiple readings

A simple results surface could present:

### Results

- Lens: **1 person = 1 vote**
- Lens: **quality-weighted reading** (optional)

### Filters

- region,
- language,
- expertise field,
- expertise level,
- verified cohort.

### Outputs shown together

- opinion map,
- top bridge statements,
- top reasons pro and con,
- decision outcome,
- decision protocol and time window,
- implementation and accountability tracking.

The key principle is that the user should be able to move from consultation to reasoning to decision to follow-through without leaving the same civic logic.

---

## 19. One-sentence governing rule

**ethiKos keeps source civic facts sovereign, makes readings explicit, and turns public participation into structured, auditable decisions that can actually be carried through.**
