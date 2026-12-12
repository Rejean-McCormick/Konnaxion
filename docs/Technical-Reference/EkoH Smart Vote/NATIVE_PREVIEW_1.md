# EkoH — native preview / 1 (development)

C01/C03 bridge. The existing compact v9 artifact + state pair is accepted;
there is no new Kristal format, no migration or database write.

- GET `me/native-dossier/context/` under the existing World-specific v1 EkoH API.
  Requires an authenticated active human account, no persona, and the existing
  exact auxiliary schema guard. Response gives the server world_id, release_id,
  and a private holder reference. This is an EkoH deployment-local reference
  derived via HMAC from the authenticated account and join date. It is not a
  portable external identity, a signature or a certification. A SECRET_KEY
  rotation would change this ref: establish a persistent binding/rotation
  policy before durable admission. Never infer a holder from an external name.
- POST `me/native-dossier/preview/`, JSON, existing Django session + CSRF.
  Command fields exactly `scope` (world_id and release_id from context),
  `operation` (bind_blank or preview), `capsule` (artifact and state).
  bind_blank accepts only an unbound non-synthetic empty revision-1 capsule,
  creates a new candidate with this holder, returns its new commitments, and
  never changes the source file. preview verifies exact native pair, source
  digest, GA schema, catalogue references, and holder binding. No third-party
  claim is verified. A later revision has lineage=predecessor_required until
  persisted history exists. Preview is private, not an acceptance receipt.
  Both operations leave native_admission, share_authorized and score_eligible
  false. No grants or scores are created.
- All errors use the existing private dossier handler. No payload in logs.
- No change to FakePlant synthetic simulation, public profile, ESCO/Wikidata,
  or existing declaration services.

Next: persistent holder binding and registry plus transactional source revision
admission, explicit acceptance and projection into existing declarations.
Qualify new schema provisioning and upgrades on disposable PostgreSQL before
applying to live Worlds; verify replay, conflict, consent revision invalidation
and readback. Only then integrate into Mon EkoH.
