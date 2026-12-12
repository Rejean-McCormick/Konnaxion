# Konnaxion ↔ Kristal v7 integration boundary

**Status:** current target integration boundary  
**Kristal Standard:** `7.0.0-draft.3.1`  
**Portable state foundation:** unchanged Kristal v6 `kristal_state` (`6.0.0`)

## Authority and migration model

Kristal v7 is additive. Existing v6 portable artifacts keep their bytes and identity. Konnaxion does not convert them in place and does not write Kristal/Kristall internals directly. The Da’at boundary remains responsible for mapping/compilation into Kristal-native structures.

The intended path is:

```text
Konnaxion authoritative local commit
→ durable export/outbox intent
→ immutable snapshot / ExportManifest / ArtifactRef
→ IK kristal.build.request/2.0.0 or kristal.revision.request/2.0.0
→ Da’at mapping/compilation
→ Kristal v6-compatible portable state (+ extensions.kristal_v7 where applicable)
→ Kristall registration/orchestration
→ IK kristal.artifact.ready/2.0.0
→ Konnaxion stores only domain-relevant reference/linkage
```

## v7 epistemic guards

Konnaxion integrations must preserve these distinctions:

- source assertion != derived assertion != structural relation != semantic-resonance signal != hypothesis != Mesh path;
- semantic resonance cannot establish identity, equivalence, truth, causality or authority;
- KQ/KP/KA/KS identities remain Kristall-owned semantic identifiers, not Konnaxion database keys;
- external KOS identifiers remain mappings and do not replace KQ identity;
- factorization/deduplication must preserve source membership and provenance;
- Kristal actionability and Kristall crystallization do not authorize Konnaxion mutations.

## World provenance

When Konnaxion exports World-derived information, the export must preserve stable Universe + World + exact Release provenance. Display names and an implicitly resolved later “current World” are not persistent identity.

## Canonicalization

The active lock keeps `kristal.v6:jcs-rfc8785` only for the unchanged portable v6 `kristal_state` compatibility boundary. The supplied v7 draft states that v7 meta-artifacts use a separate versioned canonicalization profile but does not name a concrete profile identifier; Konnaxion therefore does not invent one.

## IK conformance caveat

The supplied alignment handoff identifies IK reference implementation `2.0.0-dev.1` and canonical v2 Kristal build/revision/artifact-ready profiles, but the actual IK schema/TCK asset snapshot was not supplied here. Konnaxion may harden known payload requirements now, but full ALN-003/004/TCK conformance remains blocked until the canonical schema assets are available by pinned digest.

<!-- operations-documentary-20261211:begin -->
## Organisation-operations — candidate usage and recovery linkage (2026-12-11)

This documentary target adds a use case to the existing integration direction; it does not change the Standard version, portable state foundation, canonicalization or IK pins. A common descriptive Arketype profile `organisation-operations` may organize authorized civic/community governance, actor relationships, procedures, contributions and decisions, with explicit links to independently owned Orgo operational artifacts. A Konnaxion decision is not an Orgo task. No shared store, inferred equivalence or automatic reverse synchronization.

Konnaxion owns the selection and authorized export of its source data. Retain the existing commit → immutable export / ArtifactRef → IK → Da’at → native artifact route. Each export declares instance, domain, source revision and scope. World-derived exports preserve Universe, World and exact WorldRelease identity, not a later current-release alias. Keep the control plane distinct. The profile does not grant access, publication or activation.

An authorized semantic projection is not a full operational recovery backup. For managed instances, preserve the Capsule Manager/Agent Backup Set and Restore Plan model (DOC-09); for external database providers, recovery remains with the provider/owner policy. A private, exact reference to a verified recovery artifact is a candidate only, conditional on adopted native contracts and authorized access. The owner must define completeness (including media), integrity, consistency, retention, key handling and restore qualification. Do not move ownership of recovery to Da’at, Kristal or Koali.

Worlds lifecycle snapshots/forks/restore/rollback are distinct from catastrophe recovery. Respect the installed host `worlds_clone_rows = False` policy: private non-clonable rows are not copied to another release, including through a Kristal export/import. External dumps and a separately authorized disaster-recovery procedure require independent controls; this design grants no exception. PRF-24 EkoH remains a distinct personal experience design.

Before implementation: reconcile the current registry and migrations, adopted native versions, owner export scope and recovery policies; test two isolated Worlds, exact release provenance and refusal of unauthorized private transfer. Restore only in a disposable compatible target under the responsible owner's mechanism, with explicit authorization for subsequent activation. No implementation, native conformance or recovery qualification is claimed.
<!-- operations-documentary-20261211:end -->

<!-- operations-documentary-04-20261211:begin -->
## Organisation-operations — local recovery design decisions (lot 04)

Owner-review target: shared descriptive profile, independently owned Kristals. Keep the v7/v6 knowledge boundary and existing IK/Da’at integration unchanged; no local recovery step depends on Da’at or a new external bridge. A local protected recovery package is a separate candidate capability, subject to explicit owner adoption of compatible native contracts; no implicit upgrade to v9/v11. For managed instances, use the existing DOC-09 Backup Set and Agent restore authority. A self-contained Kristal may carry a verified protected copy only if the owner approves the exact encoding, completeness, retention and access policy; until then the Backup Set remains authoritative and referenced availability must be disclosed. External-provider recovery is not covered by managed Capsule procedures.

Scope and provenance must include instance, Universe, World and exact release where applicable. A World lifecycle snapshot is not catastrophe recovery. Keep the host non-clonable policy and PRF-24 distinct; no recovery into a different release, no promotion, no cross-owner import by the Kristal pipeline. A disaster-recovery policy retaining original identities for non-clonable rows is still open. First qualification uses fictional isolated instances and Worlds; prove data/media and required control-plane dependencies, missing or mismatched release refusal, restore and separate activation. No new authority, implemented capability or automatic synchronization is asserted.
<!-- operations-documentary-04-20261211:end -->

<!-- operations-documentary-07-20261211:begin -->
## Lot 07 — Konnaxion owner recovery contract design 0.1

PRF-25 and lot 06 synthetic v9 experiments provide a descriptive and technical basis, not adoption of a new Konnaxion native contract. Proposed logical contract ID `konnaxion.recovery-point`, version `0.1-draft`; it remains separate from `orgo.recovery-point`. First qualification is a managed disposable instance using the existing DOC-09 Backup Set/Restore Plan/Agent lifecycle; external database providers and disaster recovery for non-clonable private rows remain separate blocked scopes. The Kristal may carry a protected exact copy of a verified Backup Set only with responsible owner authorization. No alternative authoritative backup repository, and no direct SQL restores from Kristal.

Candidate recovery manifest commits to owner, instance, exact backup identity and consistency point, capsule/application/schema version, authorized scope, Universe/World/exact WorldRelease identities and seed/migration provenance, member roles/paths/sizes/plaintext digests, explicit exclusions and prerequisites. Include all required database, media, approved metadata and dependencies declared by DOC-09; do not silently include secrets, private EkoH rows for cross-release transfer or raw external-provider credentials. A full disaster-recovery backup may contain private data, but the host non-clonable marker continues to prohibit copying those rows to a different release. No recipe for same-identity disaster recovery is authorized here. Until approved, test only fictional scopes that do not require that exception. No mutable current-release alias. No assumption that a World snapshot is a Backup Set. Semantic projections have their own authorized coverage and independent identities.

Use the same proposed local v9 logical-manifest / native-blob separation as Orgo: independently verify canonical logical commitment and all physical members, reconstruct the exact native backup set with safe paths in restricted staging, verify complete availability and version compatibility before the owner restore gate. Only Agent may execute managed restore. Security Gate, Restore Plan, postflight and separate activation are mandatory. Encryption/key handling, storage/retention agreement and native owner adoption require explicit approval and proof. Preserve v7/v6 and IK routes unchanged; local conservation has no Da’at dependency. First qualification requires two isolated synthetic Worlds and negative scope/release tests. No production restore, migration, new endpoint or active native contract is asserted.
<!-- operations-documentary-07-20261211:end -->
