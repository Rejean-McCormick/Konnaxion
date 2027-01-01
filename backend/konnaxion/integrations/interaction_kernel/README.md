# Konnaxion Interaction Kernel adapter

Konnaxion-owned boundary for Interaction Kernel `ik/1.1`.

- `DecisionRecord` and `InteractionEmission` live in the main ethiKos app.
- `publish` freezes the canonical decision artifact.
- `execute` creates/replays one durable `governance.decision.execute/1.0.0` emission.
- World/release metadata is optional transport context; this package does not import `konnaxion.worlds`.
- Orgo impacts enter through `/api/integrations/ik/konnaxion/interactions/`.

## Operational reconsideration

The same authenticated ingress admits `operational.reconsideration.recommended/1.0.0` as an advisory event.
The receiver requires a bound `IK_ORGO_ALLOWED_ORGANIZATION`, a matching published decision and original
`governance.decision.execute` emission, its interaction ID in `causation_id`, and the original correlation.
The sender must match the original destination and return the original Konnaxion World and release.
The initial execution receipt must pass the existing IK binding checks.

For a scoped deployment, provide the trusted `IK_KONNAXION_UNIVERSE`, `IK_KONNAXION_WORLD` and
`IK_KONNAXION_RELEASE` (release number) when the request lacks an existing trusted World context.
The receiver requires the current release and a ready schema. Apply migration
`ethikos.0010_orgoreconsideration` to the admitted release before use.

An admitted event returns HTTP 202 and the stored acceptance receipt. Replays reuse that receipt.
The inbox holds the advisory event alongside its original emission. It never reopens a decision,
changes its baseline, creates an impact or issues a final receipt. The local profile requires one to
100 non-empty reason codes, forbids incoming authority claims and limits request bodies to 64 KiB.
