# Recipient-specific discovery batching — 2026-12-14

The native discovery path reuses the outer authenticated World transaction
and groups reads of selected grant IDs. It does not introduce a shared
cache, a public index, a score, or a new consent model. The exact current
resource and linked experience revision remain checked. The same
transaction-scoped grant, competence and experience advisory-lock keys
are used, acquired in deterministic batches. Resource reads use exact
owner/resource pairs; current withdrawal and revisions are preserved.

Eligibility uses the existing Worlds resolver's runtime function on the
current loaded World, verifies the global table locations, and checks
active human accounts, confidentiality and optional organization scope.
Context is checked before reading resources and freshly after acquiring
locks. All checked projections, including off-page matches, are again
read and compared before results are returned. Temporal checks remain
live; no raw grant is counted or capped before authorization.

The single-grant API is unchanged. The disposable PostgreSQL qualification
compares the optimized output to the original single-grant path, measures
SQL query counts and exercises private World isolation, CSRF, anonymity,
linked revisions, purpose separation, lens and revocation. The live
qualification reuses the 12 existing test accounts and 29 shares without
creating or restoring grants, measures six skill-search latencies and
continues the two TeamBuilder scenarios only when exact expected test
identities are returned. Targeted frontend request deadlines are extended
only for discovery and team handoff, without changing other endpoints.
