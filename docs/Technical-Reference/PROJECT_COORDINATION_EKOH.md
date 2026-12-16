# Project coordination — local FakePlant qualification (2026-12-13)

The existing KeenKonnect project workspace now calls the authenticated
`GET/POST keenkonnect/projects/{id}/coordination/` owner action for the
local development World fp-electromecanique-informatique, release 132.
No production admission, global identity federation or active IK index
change is implied. The project creator must be an authenticated human in
the physical domain schema, DEBUG and loopback only. School projects remain
excluded. Non-FakePlant Worlds and other users cannot use this connector.

The view reads real project tasks and explicit membership records. It
lets the project creator select up to six open tasks; only the canonical
minimal work payload is derived on the host. No person or personal EkoH
record is transferred. The scoped Orgo credential is read locally from
the DPAPI file previously issued by its native identity API; it never
reaches the browser. The fixed loopback Orgo API is checked for exact
tenant, World and scopes. Stable source idempotency and live read-back
prevent duplicate work. The returned canonical Task IDs and source
digests are saved as project-local reserved control resources. Generic
resource endpoints cannot create, update, read or delete those records.
A remote success before local commit can be safely reconciled by the
same source command. The two task statuses are independently displayed.
No automatic assignment or status synchronization is introduced.

The Katalyse card reads the latest stored signed-draft return and its
bound feedback, checking the stored projection digest and source scope.
This is historical evidence, not a new live signature verification;
the ephemeral keys from the qualification lane are already destroyed.
No acceptance, publication, or new Katalyse analysis is triggered here.
Human-controlled Katalyse launch/review from the project remains a
separate next step. No migrations, new catalogue, or credential resets.

Qualification: test_coordination.py verifies contract and receipt
logic; qualify_ui.py exercises the actual owner UI on p7, exact previous
Orgo task IDs, stale-release/anonymous denial, replay, and the historical
non-accepting Katalyse return. Typecheck and Django check run on install.
